from app.links import generate_code


def test_generate_code_default_length():
    code = generate_code()
    assert len(code) == 6


def test_generate_code_custom_length():
    code = generate_code(10)
    assert len(code) == 10


def test_generate_code_uniqueness():
    """1000 кодов должны быть уникальны."""
    codes = [generate_code() for _ in range(1000)]
    assert len(set(codes)) == 1000


def test_generate_code_alphanumeric():
    """Код содержит только буквы и цифры."""
    for _ in range(100):
        code = generate_code()
        assert code.isalnum()
