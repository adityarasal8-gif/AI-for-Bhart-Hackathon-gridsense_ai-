INR_TO_KZT_RATE = 6.0


def inr_to_kzt(amount_in_inr: float) -> float:
    return round(float(amount_in_inr) * INR_TO_KZT_RATE, 2)


def kzt_to_inr(amount_in_kzt: float) -> float:
    return round(float(amount_in_kzt) / INR_TO_KZT_RATE, 2)


def format_kzt(amount_in_kzt: float, decimals: int = 0) -> str:
    return f"₸{float(amount_in_kzt):,.{decimals}f}"


def format_kzt_from_inr(amount_in_inr: float, decimals: int = 0) -> str:
    return format_kzt(inr_to_kzt(amount_in_inr), decimals)