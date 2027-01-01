# socialnet

Ekstraksi data publik dari **Instagram, Facebook, YouTube, TikTok, X (Twitter), Threads, LinkedIn, dan Reddit** dalam satu format. Bisa dipakai dari Python, Jupyter, terminal, Node.js, atau npx.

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

✅ tanpa kredensial · 🔑 butuh kredensial · ❌ tidak tersedia

| Platform | get (URL) | posts | profile | search | comments |
| --- | :---: | :---: | :---: | :---: | :---: |
| YouTube | ✅ | ✅ | ✅ | ✅ | ✅ |
| TikTok | ✅ | ✅ | ❌ | ❌ | ❌ |
| X (Twitter) | ✅ | 🔑 | 🔑 | 🔑 7 hari | 🔑 7 hari |
| Instagram | ✅ video/reel | 🔑 akun profesional | 🔑 akun profesional | 🔑 hashtag | ❌ |
| Facebook | ✅ video/reel | 🔑 Page | 🔑 Page | ❌ | 🔑 Page |
| Threads | 🔑 | 🔑 | 🔑 | 🔑 | ❌ |
| LinkedIn | ❌ | 🔑 Page sendiri | ❌ | ❌ | ❌ |
| Reddit | 🔑 | 🔑 | 🔑 | 🔑 | 🔑 |

Untuk yang bertanda ❌, simpan halaman dari browser (Ctrl+S) lalu jalankan `socialnet parse halaman.html`. Hasilnya sebatas metadata yang ditanam situs di HTML (judul, deskripsi, gambar, kadang jumlah like).

Yang perlu diketahui:

- **Reddit**: akses tanpa login sudah ditutup, app baru tidak diterima sejak 31 Oktober 2026, dan API publik berakhir Maret 2027.
- **X**: API dihitung per pemakaian, jadi `-n` besar berarti biaya lebih besar.
- **Tanpa kredensial** berarti lewat [yt-dlp](https://github.com/yt-dlp/yt-dlp) atau oEmbed. Platform sering berubah dan bisa meminta login; kalau tiba-tiba gagal, coba `pip install -U yt-dlp` lebih dulu.

Jalankan `socialnet status` untuk melihat yang siap dipakai di komputermu.

## Terminal

```bash
socialnet get https://www.youtube.com/watch?v=jNQXAC9IVRw
socialnet get URL1 URL2 URL3 -o video.jsonl
socialnet posts tiktok @username -n 30 -o tiktok.csv
socialnet comments https://www.youtube.com/watch?v=jNQXAC9IVRw -n 200 -o komentar.csv
socialnet profile youtube @YouTube
socialnet parse halaman.html
```

Opsi: `-n` jumlah, `-o` file (`.json`, `.jsonl`, `.csv`), `-f` format layar, `--raw` data mentah, `--delay` jeda antar permintaan.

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

## Kredensial

Salin `.env.example` menjadi `.env`, lalu isi yang kamu punya. Environment variable dan `SocialNet(credentials={...})` juga bisa.

| Platform | Variabel |
| --- | --- |
| YouTube (opsional, lebih stabil) | `YOUTUBE_API_KEY` |
| X | `X_BEARER_TOKEN` |
| Facebook | `FACEBOOK_ACCESS_TOKEN` |
| Instagram | `INSTAGRAM_ACCESS_TOKEN`, `INSTAGRAM_USER_ID` |
| Threads | `THREADS_ACCESS_TOKEN` |
| LinkedIn | `LINKEDIN_ACCESS_TOKEN`, `LINKEDIN_API_VERSION` |
| Reddit | `REDDIT_CLIENT_ID`, `REDDIT_CLIENT_SECRET`, `SOCIALNET_USER_AGENT` |

### Cookies

Kalau YouTube, TikTok, Instagram, atau Facebook meminta login, ekspor cookie akunmu sendiri ke `cookies.txt` (format Netscape) lalu:

```bash
socialnet get https://www.instagram.com/reel/ID/ --cookies cookies.txt
```

```python
sn = SocialNet(cookies="cookies.txt")
```

Tiap permintaan dicoba tanpa login dulu; cookies hanya dipakai kalau platform memintanya. Isi file ini setara dengan password: jangan dibagikan atau di-commit. Platform juga bisa membatasi akun yang dipakai untuk otomasi, jadi sebaiknya jangan pakai akun utama. Cookies tidak membuka fitur yang butuh token API di tabel atas.

## Kolom hasil

`platform, type, id, url, author, author_name, title, text, created_at, likes, comments, shares, views, followers, media, tags, source`

Angka kosong berarti platform tidak memberikannya, bukan nol. Kolom `source` menunjukkan asal data: `api`, `ytdlp`, `oembed`, atau `html`.

## Pemakaian yang bertanggung jawab

Alat ini hanya membaca data yang boleh kamu akses. Tidak ada pemecah CAPTCHA, rotasi proxy, atau akun palsu, dan alat berhenti saat platform menolak. Kamu bertanggung jawab mematuhi ketentuan tiap platform, hak cipta, dan UU Pelindungan Data Pribadi. Untuk riset, ambil data secukupnya dan anonimkan nama akun sebelum dipublikasikan.

## Pengembangan

```bash
pip install -e ".[dev]" && pytest
npm test
```

Workflow `release.yml` menerbitkan ke PyPI dan npm saat tag `v*` didorong. Atur dulu *trusted publisher* di kedua situs itu.

Lisensi MIT.
