from tools.factory.charts import text_tokens


def test_colon_and_ellipsis_stay_on_red_word():
    assert text_tokens("One *standard*: an old English *wine* measure.") == [
        ("ONE", False), ("STANDARD:", True), ("AN", False), ("OLD", False), ("ENGLISH", False), ("WINE", True), ("MEASURE.", False)]
    assert text_tokens("Heavy sour: *cheaper*...") == [("HEAVY", False), ("SOUR:", False), ("CHEAPER...", True)]
    assert text_tokens("*Hydrocracker*: diesel and jet.")[0] == ("HYDROCRACKER:", True)


def test_multiword_red_and_plain_words():
    assert text_tokens("Where does *every gallon* go?") == [
        ("WHERE", False), ("DOES", False), ("EVERY GALLON", True), ("GO?", False)]
    assert text_tokens("*Taxes*. *Blend*. *Outages*.") == [("TAXES.", True), ("BLEND.", True), ("OUTAGES.", True)]
