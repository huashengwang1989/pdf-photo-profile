# Photo Profile PDF

## Usage

```python
python pdf-photo-profile <path-to-folder> --title "This is the title for the PDF" --filename "output-filename.pdf" --size A4 --orientation vertical
```

`<path-to-folder>` is optional; defaults to the current directory when omitted (so running with no args processes the folder you're `cd`'d into).

## Params

`--title / -t`: Optional. Title for the PDF. Display as heading at Page 1. Ignore if this is not specified.

`--filename/ -f`: Optional. Output filename. If not specified, use `"compiled-photos.pdf"`. Output PDF should be in the same folder. If there is one with the same name for the PDF, append `"_001"` behind; (if there is already `"_001"`, then make the new one `"_002"`, and so on.)

`--size / -sz`: Optional. Page size. Default `A4`. May specify `A4` / `letter` / `legal` / `A3` / `A5` / etc. (any size name supported by reportlab).

`--orientation / -o`: Optional. Page orientation. Default vertical. Specify `v` / `vertical` for vertical (portrait), or `h` / `horizontal` for horizontal (landscape).

`--column / -c / -col`: Optional, number. If not specified / 0 / invalid, make it 5. Otherwise, take the number.

`--col-gap-size / -cg` and `--row-gap-size / -rg`: Optional. `default` / `medium` / `small` / `narrow`. default/medium take current; small/narrow make it half. Adjusts column (col) and row gaps separately.

`--page-margin / -pm`: Optional. `default` / `medium` / `small` / `narrow` (same as above). Applied to both side page margins and top/bottom margins.

`--jobs / -j`: Optional, number. Parallel worker processes for thumbnail generation. Default one per CPU core; `1` = sequential.

`--quiet / -q`: Optional. Suppress the progress bar and per-page logging.

`--dpi`: Optional. Default as current (built-in thumbnail cap). User may set like `72`, `150`, `300`... (any number). Sizes thumbnail pixels relative to the printed square.

`--preview`: Optional. If set, generate page 1 only (plus the ToC page when applicable, i.e. 2 pages total). Estimate the total page count from the photos / columns / rows on page 1, and append "(estimated)" behind. Output filename gets `_preview` appended (before the `_001` counter, which works the same way as normal). In preview, ToC entries are not clickable and page numbers show as "x", since the target pages are not generated.

`--styles / -stl`: Optional. Path to a style file (JSONC: JSON + `//` and `/* */` comments). If not specified, a `styles.jsonc` in the photo folder is used automatically when present. Sizes are px (1px = 1pt); colors are `#RRGGBB`. Overrides defaults and params. Styleable: page/pageContent/pageToc (padding = page margins), h1..h4, tocSection/tocLine/tocLinePage, photoRow, photoCell, photoSquare, photoInfo, filename, datetime, pagination. Properties: margin/padding (4-side / horizontal / vertical / aggregate), fontSize, lineHeight, color, fontFamily (built-in families or a .ttf/.otf path; list = basic fallback).

`--export-styles-template`: Optional. Write a `styles.jsonc` template (current defaults plus any size flags) into the folder and exit. The file name is always `styles.jsonc` (no `_001` counter). If it already exists, ask before replacing (use `--force / -y` to skip the prompt).

## Instruction

The script should scan all the photos, get their thumbnails / filenames (incl. extension), sort alphabetically (by filename).

The PDF shall looks as:

```text
// `||` represents page side

||  [ Title as H1]                                                     ||
||                                                                     ||
||             |             |             |             |             ||
||   Photo 1   |   Photo 2   |   Photo 3   |   Photo 4   |   Photo 5   ||  
||             |             |             |             |             ||
|| img_001.jpg   img_002.jpg   img_003.jpg   img_004.jpg   img_005.jpg ||
||  datetime      datetime      datetime      datetime      datetime   ||
||                                                                     ||
||             |             |             |             |             ||
||   Photo 6   |   Photo 7   |   Photo 8   |   Photo 9   |   Photo 10  ||  
||             |             |             |             |             ||
|| img_006.jpg   img_007.jpg   img_008.jpg   img_009.jpg   img_010.jpg ||
||  datetime      datetime      datetime      datetime      datetime   ||
||                                                                     ||

...

```

### Appearance

- The PDF will be a grid of photos, with 5 columns.

- Get files in alphabetical order by filename.

- Each photo occupies a sqaure real estate. For the photo itself, it should be scaled so that can be fit into the square. Note that there should be a reasonable gap in between columns and rows.

- Corresponding filenames should be placed below the photo. File name should be in small font size (~12px). When the photo square gets small (roughly > 6 columns under A4 with default margin/gap, or an equivalent square from another page size), drop the caption font one level (filename ~12px -> ~10px, datetime accordingly).

- If there is EXIF or other metadata, and has photo taking datetime, place it below. It should be in even smaller fontsize (~10px), with grey color. Leave it out if there is no such info.

- The PDF should contain all photos in the folder. If there is nested sub folders, do the images at the root folder first, then proceed to sub folders. When there are multiple subfolders, do in alphabetical order of the subfolder names.

- Subfolder photos should be appended below. The folder name itself could be the sub-title. If it is immediate subfolder, then it is H2; if it is a further level down, then make it H3; and so on. (Ignore subfolders with folder name that is the same as any photo's name which is in the same parent folder. Details see next section)

- Ignore non-photo files (except for Live photo's movie part, which see details below)

### Regarding Ones with multiple files

Ones with the same file name (from the same folder, ignore sub-folders content inside that folder) are considered "same photo".

- Sometimes when there is one photo with multiple files, e.g. RAW+JPG. List both filenames with extension, in alphabetical order. e.g.

```text

||             |
||   Photo 1   |
||             |
|| img_001.ARW
|| img_001.jpg
||  datetime    
```

- For ones with corresponding movie data, e.g. Live Photos exported from iPhone, which will be HEIF+MOV, get the thumbnail from the image (HEIF); and list both filenames -- movie ones (mov, mp4 etc.) always come after image filenames.

- For ones with corresponding folder name, e.g.

```text
- image_001.jpg
+ image_001
  - image_001_photo.jpg
  - image_001_video.mp4
```

The folder is in fact exported ones from the original image in different cases. For example, live photos from Insta360 Luna Ultra have corrsponding movie part embedded in the JPG; Or, some Apps have ability to take photos in Apple Log (e.g. Storm Camera by MediaStorm). I may export the ones with LUT in the folder of the same name. Regardless the case, the folder shall be ignored, and use the original image as thumbnail in PDF will be sufficient.

### Regarding Bookmarks and Table of Contents

- Always add PDF bookmarks / outline (viewer sidebar navigation) from the title and H2/H3/... headings.

- Add a printed ToC as the first page, below the main title (when there is one; if no title, use a "Table of Contents:" heading instead). Entries are clickable and redirect to the corresponding page, with photo-page numbers at the right, indented by nesting depth.

- The ToC page should only be present when there is a subfolder with contents ("valid subfolder"), AND it is not a lone entry: the root has adjacent photos, or there are >= 2 valid subfolders, or the sole subfolder has further valid subfolders nested inside.

- The ToC page has no page number; page 1 starts from the photos' page.

### Regarding Page Style

- Page cut should NOT be in between photo and corresponding filenames / datetime.

- Page cut should NOT in front of first row of the photo grid -- as in this case, the header (especially for subfolder case) will be at the end of a page. This is not ideal.

- First level subheaders (H2) should always start on a new page, EXCEPT the first one (which may sit underneath the main title / root photos). Avoid introducing a blank page in front. Subsequent levels (H3, H4...) need not start a new page -- simply avoid being at the end of a page (i.e. must have photo row(s) below the header).

- Add a top margin above subheaders, with the amount dependent on the level (larger for H2, tapering for H3, H4...). Also add a margin below headers: ~1 line height for H1, ~0.8 line height for H2, and so on (tapering).

- Make the page number at the bottom right corner: `<page> / <total>`

## Code Style

Write clean and maintainable codes, with types (for ones supported with Python)

If a file is too long, consider split out the functions to helper files. You may create corresponding folders for better organisation.
