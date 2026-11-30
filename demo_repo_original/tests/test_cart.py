from cart import cart_total, line_total


def test_line_total():
    assert line_total(4, 3) == 12


def test_cart_total():
    assert cart_total([(4, 3), (10, 1)]) == 22
