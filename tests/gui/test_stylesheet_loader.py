# coding: utf-8

import re
from pathlib import Path

from paintjob_designer.gui.stylesheet_loader import StylesheetLoader


class TestStylesheetLoader:

    def test_dir_token_becomes_the_folder(self, tmp_path):
        (tmp_path / "a.qss").write_text('url("$qss_dir/x.png")', encoding="utf-8")

        assert StylesheetLoader(tmp_path).load("a.qss") == f'url("{tmp_path.resolve().as_posix()}/x.png")'

    def test_every_image_of_the_app_stylesheet_exists(self):
        urls = re.findall(r'url\("(.+?)"\)', StylesheetLoader().load("app.qss"))

        assert urls
        assert all(Path(url).is_file() for url in urls)
