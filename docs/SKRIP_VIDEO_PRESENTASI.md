# SKRIP & PANDUAN VIDEO PRESENTASI WALKTHROUGH (PERTEMUAN 15)
**Durasi Total:** 10 – 15 Menit  
**Platform Unggahan:** YouTube (Public / Unlisted)  
**Format Judul:** `[PjBL RPL] Sistem Informasi Akademik (SIAKAD) & KRS - Kelompok [Nama Kelompok] [Kelas]`

---

## STRUKTUR & PEMBAGIAN WAKTU VIDEO

### **Bagian 1: Pembukaan & Latar Belakang Masalah (00:00 - 02:30)**
* **Visual:** Wajah anggota kelompok (atau slide presentasi judul proyek) + cuplikan berita/ilustrasi kendala SIAKAD kampus.
* **Poin Penjelasan:**
  * Salam perkenalan anggota kelompok.
  * Penjelasan latar belakang studi kasus: Sering terjadi *HTTP 504 Gateway Timeout* dan *Race Condition* saat 15.000 mahasiswa mengisi KRS secara serentak.
  * Target solusi kelompok: Membangun arsitektur yang mampu menangani minimal **500 Requests Per Second (RPS)** dengan latensi di bawah 2 detik dan aman dari perebutan kuota kelas.

### **Bagian 2: Analisis Kebutuhan & Use Case Diagram (02:30 - 05:00)**
* **Visual:** Menampilkan *Use Case Diagram* (`use_case_sistem_input_krs.png`).
* **Poin Penjelasan:**
  * Menjelaskan 3 aktor utama: **Mahasiswa**, **Dosen Wali**, dan **Admin Akademik**.
  * Menjabarkan Kebutuhan Fungsional (FR) seperti Login, Lihat Mata Kuliah, Isi/Ubah KRS, Validasi KRS, hingga Kelola Mata Kuliah.
  * Menjabarkan Kebutuhan Non-Fungsional (NFR) terkait performa dan konkurensi.

### **Bagian 3: Perancangan Arsitektur & 3 Pilar Parnas (05:00 - 07:30)**
* **Visual:** Menampilkan Diagram Arsitektur StarUML (`Pratinjau_Arsitektur_KRS.png`).
* **Poin Penjelasan:**
  * Penjelasan standar arsitektur **IEEE 42010**.
  * Penjelasan penerapan **3 Pilar Parnas**:
    * *Information Hiding:* Modul penyimpanan data disembunyikan di dalam masing-masing direktori (`auth`, `mahasiswa`, `mata_kuliah`, `pendaftaran`).
    * *High Cohesion & Low Coupling:* Pemisahan tanggung jawab yang jelas antar modul agar tidak saling bergantung secara ketat.

### **Bagian 4: Demo Antarmuka Web (UI/UX) & Sistem (07:30 - 10:30)**
* **Visual:** Browser membuka **`http://127.0.0.1:8000/`** (Tampilan *SIAKAD Nusantara*).
* **Poin Penjelasan:**
  * Mendemokan proses login sebagai mahasiswa (`2301001` / `password123`).
  * Menunjukkan halaman katalog mata kuliah dan sisa kuota *real-time*.
  * Mendemokan pengisian KRS dan pembatalan kelas.
  * Menunjukkan dokumentasi API di `http://127.0.0.1:8000/docs`.

### **Bagian 5: Demo Coding & Struktur Skeleton Code (10:30 - 12:30)**
* **Visual:** Membuka VS Code memperlihatkan struktur folder dan file `pendaftaran/service.py`.
* **Poin Penjelasan:**
  * Menunjukkan kode penggunaan **`threading.Lock`** yang berfungsi mencegah *race condition* saat kuota kelas menipis.
  * Menjelaskan fungsi validasi batas SKS berdasarkan IPS mahasiswa.

### **Bagian 6: Demo Stress Testing & Hasil Analisis (12:30 - 14:30)**
* **Visual:** Terminal PowerShell saat menjalankan pengujian beban `k6 run load_test.js`.
* **Poin Penjelasan:**
  * Menjalankan k6 dan memperlihatkan terminal merespons beban hingga 500 Virtual Users.
  * Menunjukkan hasil akhir terminal: **Throughput ~626 RPS**, **Latency rata-rata ~331 ms**, dan **0% error**.
  * Menyimpulkan bahwa sistem berhasil memenuhi seluruh target NFR proyek.

### **Bagian 7: Penutup (14:30 - 15:00)**
* **Visual:** Wajah anggota kelompok / Slide penutup.
* **Poin Penjelasan:**
  * Kesimpulan singkat proyek akhir.
  * Ucapan terima kasih kepada dosen pengampu mata kuliah Rekayasa Perangkat Lunak.
  * Salam penutup.

---
*Tips Perekaman: Gunakan OBS Studio atau Zoom untuk merekam layar dan suara dengan jernih. Pastikan suara mikrofon terdengar jelas dan durasi berada di rentang 10 sampai 15 menit.*
