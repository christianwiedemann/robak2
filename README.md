# Robak2

My build of the [Robak 2](https://robaki.dev) 3D-printed 1/10 RC car, controlled by two Bambu Lab CyberBrick ESP32-C3 boards over ESP-NOW.

| Folder | Contents |
|:---|:---|
| `esp32/` | MicroPython firmware (remote + car), deploy script, tests, hardware docs. See [esp32/README.md](esp32/README.md) |
| `model_files/` | Robak 2 v2.2.0 printable parts (STL/3MF) |
| `print_jobs/` | Sliced print jobs for Bambu Lab H2D and A1 mini |
| `custom_parts/` | My own add-on parts (SolidCraft `.sc` sources plus STL/3MF): tower housing, LED strip holder, joystick cap, beadlock wheel rim (`felge_beadlock*`, ring held by 6 × M3 × 8; `felge_beadlock_druck.3mf` is the Bambu Studio project for the H2D) |
| `felge.3mf` | Wheel rim (12 mm hex) |
| `aliexpress_shopping_list.md` | Non-printed parts |

## License / attribution

The Robak 2 design in `model_files/` and the print jobs derived from it are by **robaki.dev**
([Printables](https://www.printables.com/model/119715-robak-2)) and licensed under
[CC BY-NC-SA 4.0](http://creativecommons.org/licenses/by-nc-sa/4.0/).
