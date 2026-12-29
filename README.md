# M4 Catalogue Builder

**[Download v1.0 ZIP](https://github.com/sosborne-godaddy/M4-Catalogue-Builder/releases/download/v1.0/M4-Catalogue-Builder-v1.0.zip)** · [Offline HTML builder](https://github.com/sosborne-godaddy/M4-Catalogue-Builder/releases/download/v1.0/M4-Catalogue.html) · [Release notes](https://github.com/sosborne-godaddy/M4-Catalogue-Builder/releases/tag/v1.0)

Build a static HTTP catalogue from nested game folders. The scanners
check headers and sizes, skip unsupported files and sort by title. They
copy games to a flat download folder and leave the originals in place.
Only distribute images you have permission to share.

Use M4 Navigator v1.0 for custom sources.

![Catalogue Builder showing three local CPR images ready to export](screenshots/builder.png)

*Example collection in Edge. Only the Save Counter demo is included.*

## Try the included demo in CPCSyntaxError

Copy [M4FE.CFG](M4FE.CFG) to the emulator SD card's `m4` folder.
If a config already exists, add the example line to it instead. From the
extracted folder run

    python -m http.server 8080 --bind 127.0.0.1 --directory demo

Keep that terminal open. Enable the Navigator ROM and run `|NAV`.
Choose an empty download folder and press **R**, then **2** for Local demo
if it is the first custom entry. Press **D** for Save Counter and **Enter**
to launch. Stop the server with Ctrl+C.

For a real Plus use the PC's LAN address in both the bind option and the
SD configuration. Only serve the generated site on a trusted network.
For your own collection, replace demo with the generated directory and
set the final field to the number of index files. Use one line per catalogue in `/M4/M4FE.CFG`. Replace the example IP with your server address.

```text
Homebrew|192.0.2.10:8080/games/|1
```

## Desktop

1. Open [M4-Catalogue.html](M4-Catalogue.html) locally in Edge or Chrome.
   The browser may call folder selection an upload. Processing is local.
2. Choose the parent folder of the collection or drop folders onto the
   page. Review accepted titles and skipped images. Filters affect the
   preview only.
3. Click **Download ZIP** and extract into a fresh web directory. Keep
   all indexes alongside the files folder. Use Python for collections
   approaching the 4 GiB ZIP limit.

Hosting the HTML page on a VPS still selects files on the visitor's
computer. Use the script below to scan folders on the server itself.

## VPS

Copy [catalogue.py](catalogue.py) to the server. It needs only Python 3.
Keep the source outside the served directory so unrelated files and
saves remain private.

    python3 catalogue.py /srv/cpc-games /var/www/m4

Alternatively run `python3 catalogue.py` from the folder containing the
game subfolders and script. It creates `m4-site` under the working directory.
Serve that generated folder. The scan skips dot files, dot directories,
symbolic links and the output folder. Tape files and archives are ignored.

Use a new output directory on the first run. Rerun the same command to
refresh. This replaces the generated directory, including stale copies.
Keep its .m4catalogue inventory file and put edits in the source folders
only. The script checks output names and sizes before replacement. An
empty scan leaves the last site intact. Allow disk space for both builds.

IDs use the last six base-36 digits of the CRC32 of the NFC-normalised
UTF-8 path relative to the selected root. Adding unrelated games leaves
existing IDs alone. Moving or renaming an image can change its save name.
Choose a common parent for folders with identical relative paths. HTML
reports duplicate IDs and skips later entries. Python stops on a collision.

## Optional curated CSV

Edit [games.csv](games.csv). Give each image a stable ID of one to six
uppercase letters or digits, a title, a path relative to the CSV and a
description. Quote fields containing commas. Use printable ASCII for titles
and descriptions. Changing the title or ID may change the save filename.
Only use trusted manifests and games you have permission to distribute.

From this folder run the following with Python 3. Use a new output directory
so old games cannot accidentally be included in a new release.

    python catalogue.py games.csv site
    python -m http.server 8080 --bind 127.0.0.1 --directory site

The second command previews the site on the PC only. For hosting, serve
just the generated directory over HTTP without redirects to HTTPS.
Plain HTTP does not authenticate the server or protect the download.

## File format

* /index.m4 holds the first 32 games. Additional lists are /index2.m4,
  /index3.m4 and so on. CSV mode preserves row order.
* /files/HB0001 contains the example cartridge bytes. Each file uses its
  ID without an extension. Serve the bytes unchanged.

The generator checks the header and length of CPR, standard and extended
DSK, and flat 64 or 128 KiB SNA images. The launcher detects the format
again after download. A valid header cannot guarantee a game works.

An index begins with ASCII `*02*` and 234 spaces. Each record has a
6-byte ID, 64-byte title and 164-byte description, padded on the right
with spaces. There are no line breaks. The description begins with
`Gaming related stuff > CPR > ` or the corresponding type for compatibility
with the existing filter. The maximum index size is 7,726 bytes.

## Licence

The [MIT License](LICENSE) covers the offline HTML builder, Python tools and included Save Counter demo. Keep the copyright and permission notice with copies or substantial portions of this software.

Games and other files you add to a catalogue keep their own terms. Obtain permission before sharing them.
