# Real chapter proof

The draft assets remained private. Their four GitHub digests matched the downloaded files. The source was a 12-page JPEG chapter with a Word script containing 130 entries. The original 11-entry sample discussed earlier is a different input. The chapter contained no previous edited reference for comparison.

## Selected proof exports

| Source page | Raw and PNG pixels | Regions | Script | Placed | Pending indices |
| --- | --- | --- | --- | --- | --- |
| 1 | 800 × 13882 | 6 | 6 | 6 | |
| 2 | 800 × 14961 | 15 | 15 | 15 | |
| 3 | 800 × 15168 | 13 | 13 | 13 | |
| 4 | 800 × 14365 | 14 | 14 | 14 | |
| 5 | 800 × 14542 | 9 | 9 | 9 | |
| 6 | 800 × 14292 | 7 | 7 | 7 | |
| 7 | 800 × 15000 | 10 | 10 | 10 | |
| 8 | 800 × 15086 | 14 | 14 | 13 | 5 |
| 9 | 800 × 14497 | 8 | 8 | 8 | |
| 10 | 800 × 15617 | 13 | 14 | 13 | 10 |
| 11 | 800 × 14561 | 9 | 9 | 9 | |
| 12 | 800 × 15729 | 11 | 11 | 11 | |
| Total | | 129 | 130 | 128 | 2 |

The 129 regions include one protected area of display lettering. Each of the 128 placements had a native cleaning operation and a separate text layer. Studio reopened all twelve PSDs and verified layer count, wording and font. The supplied transcript also matched the native line records after whitespace normalization. Each PNG passed an exact check against the original dimensions. No pixel changed outside the proposed regions relative to Studio’s own JPEG decode.

The final unattended command completed in 448.803 seconds with status partial and exit code 3. Each page had its own Xvfb session. A previous set of individual runs took 601.084 seconds summed across overlapping jobs. The rerun matched all 128 original line records, sizes and fonts. Nine short entries had minor rendering differences after the single-word frame adjustment. Those crops were inspected again. The proof package contains one file per source page in order. Artwork, fonts, the DOCX, detailed logs and editable exports remain outside public Git history.

## Engine evidence and limitations

- Local detection used ink extents, connected contours, contrast, spatial order and script structure. No coordinates were supplied. Real artwork was kept off the hosted detector. Native network detection was previously exercised on synthetic images only.
- Studio 0.1.11 ran with Xvfb and a loopback CDP bridge. TypeRPhotoshop.bubbleBodyAt and the wand supplied native body evidence. Some pale backgrounds joined adjacent whitespace. A detected closed contour constrained those native results. In connected balloons each lobe had an interior target calculated from the distance to its boundary.
- TypeRTextMask.dilate and areasOf produced mask areas. TypeRPhotoshop.ops.fillPlain committed the clean layer. TypeRInpaint.inpaint supplied pixels for three textured balloons and one outlined small note. Restricting the donor map prevented bright characters from being copied into the dark cleaning areas.
- Smart Paste capture and commit created the text layers using the selected JSON textProps and strokes. The native paragraph compositor performed wrapping. Native layoutLayer and centredOn measured and placed the text. TypeRHarmonize.run operated per page. Profile sizes were retained on this trial, including where harmonization suggested enlargement. Reading a layer in harmonization and resizing it are different events. Studio reported 127 harmonization reads and zero unread. One text layer is therefore unaccounted for in that counter. The export and PSD reopen checks independently verified all 128 layers.
- The six PostScript names were CCMightyMouth-Regular, CCMightyMouth-Italic, CCMaladroit-Regular, AdamWarrenpro, SSRosehip-Regular and ChewedPenBBGSN. The selected presets were drawn from several folders. The dark balloons used an explicit white text override. Global Studio preferences were not imported.
- TypeRApp.exportImage and TypeRPSD.write produced the native files. PSD is the editable deliverable. No separate Studio project format was verified.
- The cropped proofs were reviewed visually. Corrections included a connected-body seam, a text overflow, bright inpainting fragments and an isolated question mark. Native wrapping can still leave short final lines and the original profile can look small in large balloons. The page 8 shout spans character art. The page 10 effect crosses a glow. Both were held out of the selected proof. This remains a review workflow. Neither the geometry nor the visual checks establish semantic correctness for another chapter.

## Visual rejection of artwork trials

Two independent native inpainting experiments on the page 10 sound effect were excluded. The first copied pieces of the Korean strokes into reconstructed pixels. The second included the darkest strokes and blocked surrounding dark donors. It removed the lettering but produced conspicuous patches on architectural details and the glow. Both passed the outside-area test. This is why pixel and layer checks alone cannot approve an effect over artwork. The delivered page preserves the effect.

An additional screen on the selected exports checked the original ink box outside a three-pixel margin around the new glyph bounds. None of the 127 light or dark balloon and title entries had high-contrast residual pixels there. The thresholds were below 120 for dark ink on light paper and above 160 for the inverse. This check excludes the note on the illustrated background and cannot detect remnants underneath the English.
