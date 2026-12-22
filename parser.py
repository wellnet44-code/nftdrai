def format_amount(amount):
    if isinstance(amount, float) and amount.is_integer():
        return str(int(amount))

    return str(amount)