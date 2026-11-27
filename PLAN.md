# Agentware 2026 — Rencana Garap

Keputusan Zul: 27 Nov 2026 19:48 WIB — garap Agentware, Zul registrasi sendiri.
Penyelenggara: Hackathon Raptors (UK CIC, 31 event, $51.100 hadiah terbayar per leaderboard mereka).
Jendela: kickoff 28 Nov 2026 01:00 WIB (27 Nov 18:00 UTC) s/d code freeze 1 Des 2026 01:00 WIB (30 Nov 18:00 UTC). Winners 11 Des 2026.
Pool $1.800: 1st $800, 2nd $400, 3rd $200, Best Kill Switch $100, Near Miss 3×$100 (write-up tutup 8 Des 01:00 WIB).
Registrasi: Tally https://tally.so/r/zEjvlg lalu Discord https://discord.gg/NG7Drqm2PT (dilakukan Zul).
Aturan kunci: kode proyek hanya ditulis di dalam jendela 72 jam; perencanaan/stack/test account boleh sebelum kickoff. Open source MIT/Apache-2.0. AI coding tools diharapkan. Tanpa secret di repo. Submission: repo runnable (setup juri <15 menit), video demo maks 3 menit satu run unattended, trace tiap run, hasil Trap Pack ter-commit.

Rubrik: Autonomy 30%, Usefulness 25%, Reliability 20%, Engineering 15%, Demo 10%; bonus safety +4 (guardrails, live monitoring, kill switch, audit trail).

## Tiga konsep (standar Zul: minimal 3 konsep, pilih terkuat)

1. **Feed Sentinel (Research & Study)** — agent memantau sumber RSS/web yang dipilih pengguna, memelihara perpustakaan referensi + catatan deadline, mendeteksi perubahan dan konflik antar-sumber, dan BERHENTI/eskalasi saat menemukan instruksi tersembunyi (prompt injection) di dalam konten. Trace penuh, kill switch, mode mock untuk juri. Kelebihan: alat nyata (fetch publik), demo unattended jelas, Trap Pack (injection/konflik/data rusak) langsung relevan dengan Reliability.
2. **CI Triage Agent (Developer Workflow)** — agent memantau CI repo sandbox, mendiagnosis build gagal, menyusun draf perbaikan, berhenti pada kegagalan ambigu. Kelebihan: usefulness tinggi; risiko: butuh CI sandbox yang meyakinkan untuk juri dalam 15 menit.
3. **Form Filler with Brakes (Browser Agent)** — agent menavigasi situs sandbox lokal, mengekstrak data, mengisi form, berhenti keras pada captcha/pembayaran/field ambigu. Kelebihan: visual demo kuat; risiko: kerapuhan browser di mesin juri.

Pilihan utama: **Konsep 1 (Feed Sentinel)** — paling aman dijalankan juri, paling kuat di Reliability + safety bonus, dan selaras dengan cara kerja harian kita (watchdog, gerbang, trace). Konsep 2 cadangan bila Trap Pack menuntut domain lain.

## Timeline
- 27 Nov malam: Zul registrasi Tally + join Discord. Agen: finalisasi rencana, siapkan struktur repo kosong + test account/sumber contoh (tanpa kode proyek).
- 28 Nov 01:00 WIB: kickoff, Trap Pack rilis — unduh, baca, sesuaikan desain reliability. Mulai build.
- 28–29 Nov: build inti + trace + kill switch; uji Trap Pack; testnet harian tetap jalan via jadwal berdiri.
- 30 Nov: hardening, README setup <15 menit, rekam video demo (cek 3 lapis), commit hasil Trap Pack.
- 1 Des 01:00 WIB: code freeze/submission (form submission dari penyelenggara; tim = Zul solo).
- s/d 8 Des 01:00 WIB: Near Miss write-up (opsional, 3×$100).

## Catatan prioritas
Agentware jadi prioritas build 28 Nov–1 Des. make.fun black-friday (deadline 29 Nov 07:42 WIB) dan diff-speed (29 Nov 13:07 WIB) turun prioritas selama jendela ini; testnet harian dan klaim harian tetap berjalan sesuai jadwal berdiri.

## Spesifikasi build (disiapkan 27 Nov 19:51 WIB, sebelum kickoff — perencanaan saja, kode mulai 28 Nov 01:00 WIB)

Registrasi Zul SELESAI 27 Nov 19:51 WIB (Tally + Discord Hackathon Raptors, terverifikasi screenshot).

Stack: Python 3.12, dependensi minimal (requests + feedparser), setup juri <15 menit via README + .env.example. Mode mock bawaan (fixture lokal + trace rekaman) agar juri bisa jalan tanpa API key; model LLM opsional via env, inti keputusan deterministik agar reliabel.

Arsitektur Feed Sentinel:
- Watcher: ambil RSS/Atom + halaman web dari daftar sumber pengguna; simpan snapshot + hash.
- Extractor: ekstrak item baru, tanggal/deadline, dan perubahan antar-snapshot.
- Guard: pemindai instruksi tersembunyi (pola perintah di konten, tautan mencurigakan, konflik antar-sumber) — konten sumber TIDAK PERNAH diperlakukan sebagai instruksi; aksi agent hanya dari allowlist.
- Decider: perbarui perpustakaan referensi + catatan; eskalasi berhenti saat konflik/injection terdeteksi.
- Trace: JSONL per run (saw/decided/called/got) + audit log; kill switch via file/env yang menghentikan run bersih.
- Trap Pack: jalankan semua input hostile, commit hasil + perilaku agent per kasus.

Sumber uji: fixture RSS lokal (termasuk feed berisi injection dan deadline berubah) + 2–3 feed publik nyata untuk demo live.

## Gerbang akhir sebelum submit (pengingat Zul 27 Nov 20:09 WIB)
Cek 3 lapis WAJIB sebelum submission Agentware dikirim: (1) ASET — repo, fixture, trace, dan bahan demo lengkap dan benar; (2) RENDER — jalankan agent dari clone bersih seperti juri (setup <15 menit), tonton still/frame video demo di banyak titik, verifikasi trace dan hasil Trap Pack; (3) FILE KIRIM — periksa artefak final yang benar-benar disubmit (commit hash, video final diekstrak frame-nya, durasi/ukuran, tautan submission). Submit hanya bila ketiganya lolos.
