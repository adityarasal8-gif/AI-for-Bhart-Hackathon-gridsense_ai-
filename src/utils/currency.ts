export const INR_TO_KZT_RATE = 6;

export function inrToKzt(amountInInr: number): number {
  return Number((Number(amountInInr) * INR_TO_KZT_RATE).toFixed(2));
}

export function kztToInr(amountInKzt: number): number {
  return Number((Number(amountInKzt) / INR_TO_KZT_RATE).toFixed(2));
}

export function formatKzt(amountInKzt: number, minimumFractionDigits = 0, maximumFractionDigits = minimumFractionDigits): string {
  const formatted = new Intl.NumberFormat('en-US', {
    minimumFractionDigits,
    maximumFractionDigits,
  }).format(Number(amountInKzt));
  return `₸${formatted}`;
}

export function formatKztFromInr(amountInInr: number, minimumFractionDigits = 0, maximumFractionDigits = minimumFractionDigits): string {
  return formatKzt(inrToKzt(amountInInr), minimumFractionDigits, maximumFractionDigits);
}