# ⚡ YT Downloader — MP3 & MP4

Desktop GUI application untuk download playlist atau video YouTube ke **MP3** atau **MP4**.

![Python](https://img.shields.io/badge/Python-3.8+-blue?logo=python&logoColor=white)
![PyQt5](https://img.shields.io/badge/PyQt5-GUI-green?logo=qt&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow)

## ✨ Fitur

- 🔍 Paste link playlist/video → Generate → muncul daftar video
- 🎵 **MP3 Mode** — download audio saja (128 / 192 / 256 / 320 kbps)
- 🎬 **MP4 Mode** — download video + audio (360p / 480p / 720p / 1080p / 4K)
- ✅ Pilih video mana yang mau didownload
- 📂 Custom folder output
- 📊 Progress bar & log real-time
- ⛔ Cancel download kapan saja
- 🔎 Auto-detect lokasi ffmpeg
- 🎨 Modern dark UI design

## 📸 Screenshot

<!-- Tambahkan screenshot di sini -->
<!-- ![Screenshot](assets/screenshot.png) -->

## 🚀 Cara Install

### 1. Clone repository

```bash
git clone https://github.com/MuhammadNurulFadjri/yt-mp3-downloader.git
cd yt-mp3-downloader
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Install ffmpeg

**Windows:**
```bash
winget install Gyan.FFmpeg
```

**Linux:**
```bash
sudo apt install ffmpeg
```

**macOS:**
```bash
brew install ffmpeg
```

### 4. Jalankan

```bash
python app.py
```

## 📦 Build ke EXE

```bash
build.bat
```

File `.exe` akan ada di folder `dist/`.

## 🛠️ Tech Stack

- **Python 3.8+** — Language
- **PyQt5** — GUI framework
- **yt-dlp** — YouTube downloader engine
- **ffmpeg** — Audio/video converter

## ⚠️ Disclaimer

Aplikasi ini untuk penggunaan pribadi. Pengguna bertanggung jawab atas konten yang diunduh.

## 📄 License

[MIT License](LICENSE)

---

Made with ❤️ by **Dx Project**
