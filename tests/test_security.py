from app.auth.security import hash_password, verify_password


def test_password_hashing():
    hashed = hash_password("ERDS1234")

    assert hashed != "ERDS1234"
    assert verify_password("ERDS1234", hashed)
    assert not verify_password("WrongPassword", hashed)


def test_value_that_is_not_a_hash_never_matches():
    assert not verify_password("ERDS1234", "ERDS1234")
    assert not verify_password("!", "!")
