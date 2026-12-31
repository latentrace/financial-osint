# Dated satellite pictures of a place: operator guide

Catalogue row NET-63. Driver `wt/sources/sentinel2/`, tests `tests/test_sentinel2.py`. No key and no account. The driver
writes files to a folder of yours and nothing to any graph.

## What it answers

What a place looked like from above before and after a date. Sentinel-2 is a European Union satellite program. It
passes over most land every two to five days, and an open archive keeps each picture. Give the driver a place and two dates. It lists
every picture taken between them, with the cloud over the place itself, and draws the clear ones side by side.

One pixel is 10 m. A building, a cleared field, a new road or a ship shows. A person, a car or a sign does not.

## Run it

```
python3 -m wt.sources.sentinel2.run_sentinel2 --probe
python3 -m wt.sources.sentinel2.run_sentinel2 --lat 39.2170 --lon -76.5290 --start 2024-02-15 --end 2024-08-31
python3 -m wt.sources.sentinel2.run_sentinel2 --lat 39.2170 --lon -76.5290 --start 2024-02-15 --end 2024-08-31 --half 900 --sheet
```

On Windows, write `py -3.13` for `python3`.

- `--probe` is the control. It checks that the main span of the Key Bridge in Baltimore stands on March 25, 2024 and is
  gone on April 14. The bridge fell on March 26 (National Transportation Safety Board, investigation
  DCA24MM031). Run it first. A miss means the archive or the driver has changed, and no result should be used.
- The list goes to `scenes.csv`: the time, the scene's id, the share of the picture under cloud, and whether it was read.
- `--sheet` adds `sheet.png`, the clear pictures with their times, and `sheet.json`, the record behind each one: its
  address, the pixels read and their SHA-256. It needs Pillow, which the
  toolkit's `render` extra installs (in a clone, `requirements-render.txt`).
- `--half` is half the picture's width in metres (500 unless you say otherwise). `--scenes ID,ID` draws the scenes you
  name, cloudy or not.
- `--outdir` names the folder. A folder holds one run, and a new list removes the last run's sheet.

Exit codes: 2 a control miss, an archive laid out another way, no answer, or a sheet that cannot be drawn; 3 the
network refused the host.

## What a picture can and cannot support

- **A change falls between two clear dates.** Never write that it happened on the day of the second picture.
- **It shows what changed and not who did it.** A permit, a contract or a notice has to say that.
- **Check the same months of earlier years.** Yearly work looks new every year.
- **Look once at several kilometres** (`--half 3000`). A picture 1 km wide shows nothing of the ground beside it.
- **Look at each picture yourself.** The cloud share comes from the archive's own mask, which misses thin cloud.
- **A scene marked unread is unread.** It is not a cloudy one, and it is not a date when nothing was there.

## What the host sees

The archive is on Amazon's servers. They see your network address and which 10 km block of which picture you read. They do
not get your coordinates, and the request carries a generic client name with no contact. Whoever holds those logs could
still tell which area you looked at.

## Coverage and licence

Pictures start in April 2017 over Europe and in December 2018 elsewhere. They are taken at about the same time each
morning. The data is free and open under European Union law. A picture you show to anyone carries the credit the sheet
prints: "Contains modified Copernicus Sentinel data", with the year.
