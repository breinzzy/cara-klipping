# Cara Kami Klipping

Pipeline klipping video panjang jadi klip vertikal 9:16 yang kami pakai
sehari-hari: cari momen, nilai momennya, potong, reframe, caption, export.
Ditulis dari praktik nyata (klip livestream GTA 6: Windah Basudara,
IShowSpeed, deanKT), bukan teori.

## Prinsip

1. **Moment-finder bukan finisher.** Tool pencari momen cuma memberi kandidat
   timestamp. Keputusan momen mana yang layak dan finishing-nya selalu manual.
2. **Show-first.** Hasil akhir dilihat manusia dulu sebelum di-upload ke mana pun.
3. **Facecam tidak boleh kepotong.** Center-crop 9:16 memotong facecam streamer.
   Layout kami split vertikal: facecam di atas, gameplay di bawah.
4. **Tidak beli/bot views.** Tidak ada engagement palsu.

## Pipeline

```
capture -> detect -> nilai -> cut -> reframe -> caption -> export -> review
```

### 1. Capture
Download sumber dengan yt-dlp. Untuk livestream panjang,
download hanya section yang dibutuhkan (`--download-sections`), bukan seluruhnya.
Catat offset: potongan section mulai di keyframe, jadi detik 0 file belum tentu
sama dengan timestamp stream. Verifikasi offset dari transkrip.

### 2. Detect (cari kandidat momen)
Dua jalur yang saling menutup kelemahan:

- **Dari omongan**: transkrip lokal (faster-whisper / Whisper, model tiny/base
  cukup) lalu cari kandidat dari kata kunci, tawa, dan lonjakan reaksi.
  Script buatan kami sendiri: `scripts/find_moments.py` (skor dari kata pemicu
  Indonesia + Inggris, kepadatan omongan, tanda seru/kapital; output
  `clip_plan.json` + `segments.txt` siap pakai untuk script split).
- **Dari visual**: PySceneDetect untuk batas scene. Momen visual tanpa omongan
  (death shot, reaksi wajah) tidak akan ketemu dari transkrip, jadi jalur ini wajib.

### 3. Nilai momennya
Kandidat dinilai manual: hook di 2 detik pertama, satu momen satu emosi,
konteks cukup tanpa penjelasan panjang, durasi total di bawah 60 detik untuk
Shorts. Susun 3-7 segmen pendek jadi satu arc (bingung -> sadar -> pilihan ->
akibat), bukan satu potongan panjang.

### 4. Cut + reframe (split vertikal 1080x1920)
Ukur posisi facecam di frame sumber dulu (jangan menebak), lalu:

- Facecam: crop area facecam, scale ke 1080x615, taruh di atas.
- Gameplay: crop mulai sesudah facecam (x >= lebar facecam), lebar crop sekitar
  596 dari 1280 (zoom 1,8x, karakter tetap kelihatan), scale 1080x1305, di bawah.
- `vstack` keduanya jadi 1080x1920, 30 fps, H.264 CRF 21, AAC 128k, faststart.

Contoh script generik ada di `scripts/build_split_clip.sh`.

### 5. Caption + judul
- Judul persisten di layar selama klip jalan.
- Caption kecil dari kata asli streamer, timestamp per kata dari Whisper.
- Teks overlay lewat `textfile=`, bukan `text='...'`: apostrof di hook
  ("I'm", "can't") merusak filtergraph ffmpeg kalau ditulis inline.

### 6. Export + review
Export 1080x1920. Cek frame di beberapa detik (awal, tengah, akhir) sebagai
gambar sebelum memutuskan upload. Screenshot pengecekan selalu nama file baru.

## Tools

| Tool | Fungsi |
|---|---|
| yt-dlp | download sumber per section |
| faster-whisper / Whisper | transkrip lokal + timestamp per kata |
| find_moments.py (buatan sendiri) | kandidat momen dari transkrip (`clip_plan.json`) |
| PySceneDetect | kandidat momen visual dari batas scene |
| OpenCV | ukur posisi facecam, framing |
| FFmpeg | cut, crop, vstack, caption, export |

## Batasan yang sudah kami temui

- Pencari momen berbasis transkrip buta terhadap momen visual.
- Center-crop 9:16 memotong facecam. Layout split vertikal kami menghindari itu.
- Offset file hasil download section bisa geser beberapa detik dari timestamp
  stream karena keyframe. Selalu verifikasi dari transkrip.
- Download YouTube dari IP server kadang kena cek bot; retry atau ganti
  player client biasanya menyelesaikan.

## Lisensi

Dokumentasi dan script di repo ini: MIT.
