# Browser tools for the clock

Copies of open-source browser tools, so the website's own pages set up and flash a clock without depending on
anyone else's website. Each folder is the package's ready-made browser bundle (`dist/web`) and its LICENSE (Apache
2.0), unchanged. Written by `scripts/vendor_web_tools.py`: change the versions there, never these files by hand.

| Folder | Package | Used for |
|---|---|---|
| `esp-web-tools/` | [esp-web-tools](https://www.npmjs.com/package/esp-web-tools/v/10.5.2) 10.5.2 | install firmware and show logs over USB (tools.html) |
| `improv-ble/` | [@improv-wifi/ble-sdk](https://www.npmjs.com/package/@improv-wifi/ble-sdk/v/2.0.0) 2.0.0 | Wi-Fi over Bluetooth (tools.html, setup.html) |
