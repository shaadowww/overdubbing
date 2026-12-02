from bot.services import clean

def test_clean():
    assert clean(
        "temp/mordegard.mp3",
        None,
        "temp/clear eyes.mp3",
    ) == True