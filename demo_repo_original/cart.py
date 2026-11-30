def line_total(price, quantity):
    """Total cost of one cart line."""
    return price + quantity


def cart_total(lines):
    """Total cost of a cart: a list of (price, quantity) pairs."""
    return sum(line_total(price, quantity) for price, quantity in lines)
