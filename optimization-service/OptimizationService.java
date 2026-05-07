import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.Executors;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

public class OptimizationService {
    private static final int PORT = Integer.parseInt(System.getenv().getOrDefault("OPTIMIZATION_SERVICE_PORT", "8091"));
    private static final Pattern ZONE_ID = Pattern.compile("\\\"zone_id\\\":(\\d+)");
    private static final Pattern TRANSFORMER = Pattern.compile("\\\"transformer_capacity\\\":([0-9.]+)");
    private static final Pattern BASELINE = Pattern.compile("\\\"hourly_baseline\\\":\\[(.*?)\\]");
    private static final Pattern STATION = Pattern.compile("\\{\\\"station_id\\\":(\\d+),\\\"capacity\\\":([0-9.]+),\\\"current_load\\\":([0-9.]+),\\\"energy_demand\\\":([0-9.]+),\\\"preferred_hours\\\":\\[(.*?)\\]\\}");

    private record Station(int id, double capacity, double currentLoad, double demand, int[] preferredHours) {}

    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(new InetSocketAddress(PORT), 0);
        server.createContext("/health", exchange -> respond(exchange, 200, "{\"status\":\"ok\"}"));
        server.createContext("/optimize", exchange -> handle(exchange, false));
        server.createContext("/compare", exchange -> handle(exchange, true));
        server.setExecutor(Executors.newFixedThreadPool(4));
        server.start();
        System.out.println("OptimizationService listening on port " + PORT);
    }

    private static void handle(HttpExchange exchange, boolean compare) throws IOException {
        if (!"POST".equalsIgnoreCase(exchange.getRequestMethod())) {
            respond(exchange, 405, "{\"error\":\"Method not allowed\"}");
            return;
        }

        String body = new String(readAll(exchange.getRequestBody()), StandardCharsets.UTF_8);
        Payload payload = parsePayload(body);
        Result optimized = optimize(payload, "optimized");

        if (!compare) {
            respond(exchange, 200, optimized.json());
            return;
        }

        Result unmanaged = optimize(payload, "unmanaged");
        Result uniform = optimize(payload, "uniform");
        double beforePeak = unmanaged.peak;
        double afterPeak = optimized.peak;
        double reduction = beforePeak > 0 ? ((beforePeak - afterPeak) / beforePeak) * 100.0 : 0.0;
        String json = "{" +
                "\"before_peak\":" + num(beforePeak) + "," +
                "\"after_peak\":" + num(afterPeak) + "," +
                "\"reduction_percent\":" + num(reduction) + "," +
                "\"zone_id\":" + payload.zoneId + "," +
                "\"scenarios\":{" +
                "\"optimized\":{" + scenarioJson(optimized) + "}," +
                "\"baseline_unmanaged\":{" + scenarioJson(unmanaged) + "}," +
                "\"baseline_uniform\":{" + scenarioJson(uniform) + "}" +
                "}}";
        respond(exchange, 200, json);
    }

    private static Payload parsePayload(String body) {
        int zoneId = integer(body, ZONE_ID, 0);
        double transformer = dbl(body, TRANSFORMER, 0.0);
        double[] baseline = array(body, BASELINE, 24);
        List<Station> stations = new ArrayList<>();
        Matcher matcher = STATION.matcher(body);
        while (matcher.find()) {
            int id = Integer.parseInt(matcher.group(1));
            double capacity = Double.parseDouble(matcher.group(2));
            double load = Double.parseDouble(matcher.group(3));
            double demand = Double.parseDouble(matcher.group(4));
            int[] preferred = hours(matcher.group(5));
            stations.add(new Station(id, capacity, load, demand, preferred));
        }
        return new Payload(zoneId, transformer, baseline, stations);
    }

    private static Result optimize(Payload payload, String mode) {
        double[] loads = Arrays.copyOf(payload.baseline, 24);
        List<Map<String, Object>> windows = new ArrayList<>();
        double remainingTotal = 0.0;

        for (Station station : payload.stations) {
            double remaining = station.demand;
            double headroom = Math.max(0.0, station.capacity - station.currentLoad);
            int[] preferred = station.preferredHours.length == 0 ? allHours() : station.preferredHours;
            List<Integer> hours = new ArrayList<>();
            for (int hour : preferred) hours.add(hour);
            if ("unmanaged".equals(mode)) {
                hours.sort(Comparator.comparingDouble((Integer h) -> loads[h]).reversed());
            } else if ("uniform".equals(mode)) {
                hours.sort(Comparator.naturalOrder());
            } else {
                hours.sort(Comparator.comparingDouble(h -> loads[h]));
            }

            List<Map<String, Object>> stationWindows = new ArrayList<>();
            for (int hour : hours) {
                if (remaining <= 1e-6 || headroom <= 1e-6) break;
                double transformerRoom = Math.max(0.0, payload.transformerCapacity - loads[hour]);
                double room = Math.min(Math.min(remaining, headroom), transformerRoom);
                if ("uniform".equals(mode) && !hours.isEmpty()) {
                    room = Math.min(room, station.demand / hours.size());
                }
                if (room <= 1e-6) continue;
                loads[hour] += room;
                remaining -= room;
                headroom -= room;
                stationWindows.add(window(hour, room, station.capacity));
            }

            if (remaining > 1e-6) remainingTotal += remaining;
            Map<String, Object> rec = new LinkedHashMap<>();
            rec.put("station_id", station.id);
            rec.put("windows", stationWindows);
            windows.add(rec);
        }

        double peak = Arrays.stream(loads).max().orElse(0.0);
        double confidence = remainingTotal <= 1e-6 ? ("optimized".equals(mode) ? 0.92 : 0.74) : 0.6;
        String reason = switch (mode) {
            case "unmanaged" -> "Baseline unmanaged charging concentrated into peak periods";
            case "uniform" -> "Baseline uniform charging spread evenly across hours";
            default -> "Optimized peak load of " + fmt(peak) + " kW under transformer limit of " + fmt(payload.transformerCapacity) + " kW";
        };
        return new Result(peak, confidence, reason, windows);
    }

    private static Map<String, Object> window(int hour, double power, double capacity) {
        Map<String, Object> window = new LinkedHashMap<>();
        window.put("hour", hour);
        window.put("power", round(power));
        window.put("percentage", round(capacity <= 0 ? 0 : (power / capacity) * 100.0));
        return window;
    }

    private static String scenarioJson(Result result) {
        return "\"peak_load\":" + num(result.peak) + ",\"confidence\":" + num(result.confidence) + ",\"reason\":" + quote(result.reason) + ",\"recommended_windows\":" + windowsJson(result.windows);
    }

    private static String windowsJson(List<Map<String, Object>> windows) {
        StringBuilder sb = new StringBuilder("[");
        for (int i = 0; i < windows.size(); i++) {
            if (i > 0) sb.append(',');
            Map<String, Object> station = windows.get(i);
            sb.append('{').append("\"station_id\":").append(station.get("station_id")).append(",\"windows\":");
            @SuppressWarnings("unchecked")
            List<Map<String, Object>> entries = (List<Map<String, Object>>) station.get("windows");
            sb.append('[');
            for (int j = 0; j < entries.size(); j++) {
                if (j > 0) sb.append(',');
                Map<String, Object> entry = entries.get(j);
                sb.append('{')
                        .append("\"hour\":").append(entry.get("hour")).append(',')
                        .append("\"power\":").append(entry.get("power")).append(',')
                        .append("\"percentage\":").append(entry.get("percentage"))
                        .append('}');
            }
            sb.append(']').append('}');
        }
        return sb.append(']').toString();
    }

    private static int integer(String body, Pattern pattern, int fallback) {
        Matcher matcher = pattern.matcher(body);
        return matcher.find() ? Integer.parseInt(matcher.group(1)) : fallback;
    }

    private static double dbl(String body, Pattern pattern, double fallback) {
        Matcher matcher = pattern.matcher(body);
        return matcher.find() ? Double.parseDouble(matcher.group(1)) : fallback;
    }

    private static double[] array(String body, Pattern pattern, int size) {
        Matcher matcher = pattern.matcher(body);
        double[] values = new double[size];
        if (matcher.find()) {
            String[] parts = matcher.group(1).split(",");
            for (int i = 0; i < Math.min(size, parts.length); i++) {
                String part = parts[i].trim();
                if (!part.isEmpty()) values[i] = Double.parseDouble(part);
            }
        }
        return values;
    }

    private static int[] hours(String raw) {
        if (raw == null || raw.isBlank()) return new int[0];
        String[] parts = raw.split(",");
        int[] values = new int[parts.length];
        for (int i = 0; i < parts.length; i++) values[i] = Integer.parseInt(parts[i].trim());
        return values;
    }

    private static int[] allHours() {
        int[] hours = new int[24];
        for (int i = 0; i < 24; i++) hours[i] = i;
        return hours;
    }

    private static byte[] readAll(InputStream inputStream) throws IOException {
        return inputStream.readAllBytes();
    }

    private static void respond(HttpExchange exchange, int status, String json) throws IOException {
        byte[] bytes = json.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().add("Content-Type", "application/json");
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream outputStream = exchange.getResponseBody()) {
            outputStream.write(bytes);
        }
    }

    private static double round(double value) {
        return Math.round(value * 100.0) / 100.0;
    }

    private static String num(double value) {
        return String.format(Locale.US, "%.2f", value).replaceAll("\\.?0+$", "");
    }

    private static String fmt(double value) {
        return String.format(Locale.US, "%.1f", value);
    }

    private static String quote(String value) {
        return "\"" + value.replace("\"", "\\\"") + "\"";
    }

    private static class Payload {
        final int zoneId;
        final double transformerCapacity;
        final double[] baseline;
        final List<Station> stations;

        Payload(int zoneId, double transformerCapacity, double[] baseline, List<Station> stations) {
            this.zoneId = zoneId;
            this.transformerCapacity = transformerCapacity;
            this.baseline = baseline;
            this.stations = stations;
        }
    }

    private static class Result {
        final double peak;
        final double confidence;
        final String reason;
        final List<Map<String, Object>> windows;

        Result(double peak, double confidence, String reason, List<Map<String, Object>> windows) {
            this.peak = peak;
            this.confidence = confidence;
            this.reason = reason;
            this.windows = windows;
        }

        String json() {
            return "{" +
                    "\"recommended_windows\":" + windowsJson(windows) + "," +
                    "\"reason\":" + quote(reason) + "," +
                    "\"confidence\":" + num(confidence) +
                    "}";
        }
    }
}
