import os

import webview

from api import Api


def main():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    api = Api()
    window = webview.create_window(
        'Monitor de Faturas — Serena',
        os.path.join(base_dir, 'ui', 'index.html'),
        js_api=api,
        width=1440,
        height=920,
        min_size=(1100, 700),
        background_color='#1A1A1A',
    )
    api.set_window(window)
    webview.start(debug=os.getenv('MONITOR_FATURAS_DEBUG') == '1')


if __name__ == '__main__':
    main()
