# RANCANGAN DAN IMPLEMENTASI ARSITEKTUR SISTEM INFORMASI AKADEMIK (SIAKAD) BERBASIS MODULAR UNTUK MENGATASI RACE CONDITION DAN BEBAN TINGGI MENGGUNAKAN FASTAPI

**Kelompok [Nama Kelompok]**  
*Mata Kuliah Rekayasa Perangkat Lunak (RPL) - Studi Kasus Lembaga Pendidikan / Perguruan Tinggi*

---

## ABSTRAK
Sistem Informasi Akademik (SIAKAD) sering mengalami kegagalan performa berupa *Gateway Timeout* dan *Race Condition* pada saat ribuan mahasiswa melakukan pengisian Kartu Rencana Studi (KRS) secara serentak. Penelitian dan proyek akhir ini bertujuan merancang dan mengimplementasikan prototipe arsitektur perangkat lunak modular dengan pendekatan *Information Hiding* (Prinsip David Parnas), *High Cohesion*, dan *Low Coupling*. Menggunakan FastAPI (Python) dan *In-memory storage* dengan pengamanan *Thread-Locking*, sistem ini diuji beban (*Stress Testing*) menggunakan *k6*. Hasil pengujian menunjukkan arsitektur mampu menangani hingga **626 Requests Per Second (RPS)** dengan rata-rata latensi **~331 ms** dan tingkat keberhasilan 100%, membuktikan keandalan sistem dalam mencegah konflik kuota kelas.

**Kata Kunci:** *SIAKAD, Rekayasa Perangkat Lunak, FastAPI, Information Hiding, Stress Testing, k6, Race Condition.*

---

## 1. PENDAHULUAN
Sistem Informasi Akademik (SIAKAD) merupakan tulang punggung operasional perguruan tinggi. Namun, arsitektur monolitik konvensional kerap gagal ketika menghadapi lonjakan trafik pada masa pengisian KRS (misalnya ribuan mahasiswa mengakses sistem dalam detik yang sama). Masalah utama yang sering timbul meliputi:
1. **HTTP 504 Gateway Timeout:** Server kewalahan menerima request simultan.
2. **Race Condition:** Kuota kelas jebol karena dua atau lebih mahasiswa mengambil kursi terakhir secara bersamaan.

Untuk mengatasi permasalahan tersebut, makalah ini merancang ulang arsitektur SIAKAD menggunakan prinsip modular berbasis *Information Hiding* serta menyertakan implementasi *Proof of Concept* (PoC) minimalis untuk divalidasi melalui uji beban ilmiah.

---

## 2. ANALISIS KEBUTUHAN SISTEM (SRS)
Berdasarkan studi kasus SIAKAD, analisis kebutuhan dibagi menjadi dua kategori utama:

### A. Kebutuhan Fungsional (Functional Requirements)
* **FR-01 (Autentikasi):** Sistem mendukung login berbasis peran (Mahasiswa, Dosen Wali, dan Admin Akademik).
* **FR-02 (Katalog Mata Kuliah):** Mahasiswa dapat melihat daftar kelas dan sisa kuota *real-time*.
* **FR-03 (Pengisian KRS):** Mahasiswa dapat memilih mata kuliah dengan validasi SKS berdasarkan IPK dan pencegahan jadwal bentrok.
* **FR-04 (Pembatalan KRS):** Mahasiswa dapat menghapus mata kuliah yang sudah diambil sebelum divalidasi.
* **FR-05 (Validasi KRS):** Dosen wali dapat menyetujui atau menolak KRS mahasiswa bimbingannya.
* **FR-06 (Kelola Mata Kuliah):** Admin dapat menambah dan menghapus mata kuliah.

### B. Kebutuhan Non-Fungsional (Non-Functional Requirements)
* **NFR-01 (Performance):** Sistem mampu menangani minimal **500 Requests Per Second (RPS)**.
* **NFR-02 (Latency):** Waktu tanggap rata-rata (latency) di bawah 2 detik.
* **NFR-03 (Reliability & Concurrency):** Mencegah terjadinya *race condition* pada alokasi kuota kelas menggunakan mekanisme *Thread-Locking*.

---

## 3. PERANCANGAN ARSITEKTUR & PRINSIP PARNAS
Perancangan sistem mengacu pada standar **IEEE 42010** dan **3 Pilar David Parnas**:

1. **Information Hiding (Penyembunyian Informasi):** 
   Setiap modul (`auth`, `mahasiswa`, `mata_kuliah`, `pendaftaran`) menyembunyikan detail penyimpanannya masing-masing. Modul luar hanya dapat berinteraksi melalui fungsi antarmuka (*interface*) yang diekspor.
2. **High Cohesion:** 
   Fungsi-fungsi yang berkaitan dikelompokkan dalam satu modul yang spesifik (misalnya seluruh aturan bentrok jadwal dan kuota berada di modul `pendaftaran`).
3. **Low Coupling:** 
   Ketergantungan antar modul diminimalkan. Modul `mahasiswa` dan `mata_kuliah` tidak saling bergantung secara langsung.

---

## 4. IMPLEMENTASI PROTOTYPE (PoC)
Implementasi kode dikembangkan menggunakan **Python 3.10+** dan **FastAPI**. Struktur direktori proyek dibagi secara modular:
* `auth/` : Modul autentikasi pengguna.
* `mahasiswa/` : Manajemen data mahasiswa dan aturan batas SKS berdasarkan IPS.
* `mata_kuliah/` : Manajemen kelas, jadwal, dan deteksi bentrok jadwal.
* `pendaftaran/` : Logika inti pengambilan KRS, kalkulasi sisa kuota, dan pengamanan `threading.Lock` untuk mencegah *race condition*.
* `main.py` : Pintu gerbang API (Router) dan penyedia frontend statis (*SIAKAD Nusantara*).

---

## 5. PENGUJIAN PERFORMA (STRESS TESTING)
Pengujian performa dilakukan menggunakan tools **k6** dengan skenario pembebanan bertahap hingga **500 Virtual Users (VUs)**.

### Hasil Pengujian:
* **Total Requests:** 31.336 request dalam kurun waktu pengujian.
* **Throughput:** **626.5 RPS** (Melampaui target minimal 500 RPS).
* **Latency (HTTP Request Duration):**
  * Rata-rata (*Average*): **331.38 ms**
  * 95th Percentile (*p95*): **682.58 ms** (jauh di bawah batas 2000 ms).
* **Error Rate:** **0.00%** (Seluruh pengecekan logika bisnis, termasuk pencegahan *race condition* dengan status HTTP 409 Conflict saat kuota penuh, berjalan konsisten).

---

## 6. KESIMPULAN
Perancangan arsitektur SIAKAD modular berbasis FastAPI dengan penerapan *Information Hiding* dan mekanisme *Thread-Locking* terbukti sangat efektif. Sistem mampu mengatasi lonjakan trafik hingga **626 RPS** dengan latensi rendah (~331 ms) serta menjaga konsistensi data kuota kelas tanpa mengalami *race condition*. Pendekatan ini sangat layak diterapkan pada sistem akademik nyata di perguruan tinggi.

---
*Dokumen ini disusun untuk memenuhi tugas Sumatif Proyek Akhir Rekayasa Perangkat Lunak (RPL).*
