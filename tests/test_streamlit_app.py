from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_app_renders_brand_and_preview():
    app_file = Path(__file__).resolve().parents[1] / "streamlit_app.py"

    app = AppTest.from_file(str(app_file)).run()

    assert not app.exception
    assert [title.value for title in app.title] == ["Intentional CI failure"]
    assert [heading.value for heading in app.subheader] == ["Interface preview"]
