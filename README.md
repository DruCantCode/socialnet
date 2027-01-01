# socialnet

Ekstraksi data dari **YouTube, TikTok, Instagram, Facebook, dan X (Twitter)** dalam satu format, tanpa API key. Halaman Threads, LinkedIn, dan Reddit bisa dibaca dari HTML yang kamu simpan. Bisa dipakai dari Python, Jupyter, terminal, Node.js, atau npx.

```bash
socialnet search youtube "data science indonesia" -n 50 -o hasil.csv
```

## Instalasi

| Cara | Perintah |
| --- | --- |
| pip | `pip install "git+https://github.com/DruCantCode/socialnet"` |
| Jupyter / Colab | `%pip install "socialnet[notebook] @ git+https://github.com/DruCantCode/socialnet"` |
| npx (tanpa instalasi) | `npx github:DruCantCode/socialnet status` |
| npm | `npm install github:DruCantCode/socialnet` |

Butuh Python 3.10+. Versi npm juga butuh Node 18+; mesin Python-nya disiapkan otomatis di folder cache saat pertama dijalankan. Setelah paket dirilis ke PyPI dan npm, cukup `pip install socialnet` atau `npx socialnet`.

## Yang bisa diambil

Tidak ada API key atau token. Kalau platform meminta login, cukup isi cookie dari akunmu sendiri.

| Platform | get (URL) | posts | profile | search | comments | Cookie |
| --- | :---: | :---: | :---: | :---: | :---: | --- |
| YouTube | ✅ | ✅ | ✅ | ✅ | ✅ | kalau diminta |
| TikTok | ✅ | ✅ | ❌ | ❌ | ❌ | kalau diminta |
| Instagram | ✅ video/reel | ❌ | ❌ | ❌ | ❌ | sering diminta |
| Facebook | ✅ video/reel | ❌ | ❌ | ❌ | ❌ | sering diminta |
| X (Twitter) | ✅ | ❌ | ❌ | ❌ | ❌ | tidak dipakai |
| Threads, LinkedIn, Reddit | ❌ | ❌ | ❌ | ❌ | ❌ | tidak dipakai |

Untuk yang bertanda ❌, simpan halaman dari browser (Ctrl+S) lalu jalankan `socialnet parse halaman.html`. Hasilnya sebatas metadata yang ditanam situs di HTML (judul, deskripsi, gambar, kadang jumlah like).

Data diambil lewat [yt-dlp](https://github.com/yt-dlp/yt-dlp) dan oEmbed. Platform sering berubah; kalau tiba-tiba gagal, coba `pip install -U yt-dlp` lebih dulu.

## Login dengan cookie

1. Buka situsnya di browser dalam keadaan login, tekan **F12**, pilih tab **Network**.
2. Muat ulang halaman dan klik permintaan paling atas.
3. Di **Request Headers**, klik kanan nilai **Cookie**, lalu **Copy value**.

Masukkan sebagai parameter:

```python
from getpass import getpass
from socialnet import SocialNet

sn = SocialNet(cookies={"instagram": getpass("Cookie Instagram: ")})
```

| Cara lain | Contoh |
| --- | --- |
| Terminal, kotak tersembunyi | `socialnet get URL --login` |
| File cookies.txt | `SocialNet(cookies="cookies.txt")` atau `--cookies cookies.txt` |
| File `.env` | `INSTAGRAM_COOKIE='sessionid=...'` (lihat `.env.example`) |
| Node.js | `get(url, { cookies: { instagram: "..." } })` |

Cookie setara dengan password. socialnet menyimpannya di memori dan hanya mengirimnya ke situs asalnya, tetapi jangan menuliskannya di kode atau notebook yang dibagikan. Platform juga bisa membatasi akun yang dipakai untuk otomasi, jadi sebaiknya pakai akun cadangan.

## Terminal

```bash
socialnet get https://www.youtube.com/watch?v=jNQXAC9IVRw
socialnet get URL1 URL2 URL3 -o video.jsonl
socialnet posts tiktok @username -n 30 -o tiktok.csv
socialnet comments https://www.youtube.com/watch?v=jNQXAC9IVRw -n 200 -o komentar.csv
socialnet profile youtube @YouTube
socialnet parse halaman.html
```

Opsi: `-n` jumlah, `-o` file (`.json`, `.jsonl`, `.csv`), `-f` format layar, `--login` tempel cookie, `--raw` data mentah, `--delay` jeda antar permintaan.

## Python dan Jupyter

```python
from socialnet import SocialNet

sn = SocialNet()
video = sn.get("https://www.youtube.com/watch?v=jNQXAC9IVRw")
print(video.title, video.views)

komentar = sn.comments(video.url, limit=200)
df = komentar.to_df()          # pandas DataFrame
komentar.save("komentar.csv")
```

Contoh lengkap ada di [`notebooks/quickstart.ipynb`](notebooks/quickstart.ipynb).

## Node.js

```js
import { get, search } from "socialnet";

const video = await get("https://www.youtube.com/watch?v=jNQXAC9IVRw");
const hasil = await search("youtube", "machine learning", { limit: 10 });
```

## Kolom hasil

`platform, type, id, url, author, author_name, title, text, created_at, likes, comments, shares, views, followers, media, tags, source`

Angka kosong berarti platform tidak memberikannya, bukan nol. Kolom `source` menunjukkan asal data: `ytdlp`, `oembed`, atau `html`.

## Pemakaian yang bertanggung jawab

Alat ini hanya membaca data yang boleh kamu akses. Tidak ada pemecah CAPTCHA, rotasi proxy, atau akun palsu, dan alat berhenti saat platform menolak. Kamu bertanggung jawab mematuhi ketentuan tiap platform, hak cipta, dan UU Pelindungan Data Pribadi. Untuk riset, ambil data secukupnya dan anonimkan nama akun sebelum dipublikasikan.

## Pengembangan

```bash
pip install -e ".[dev]" && pytest
npm test
```

Workflow `release.yml` menerbitkan ke PyPI dan npm saat tag `v*` didorong. Atur dulu *trusted publisher* di kedua situs itu.

Lisensi MIT.
