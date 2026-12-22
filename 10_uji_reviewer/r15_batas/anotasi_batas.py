# -*- coding: utf-8 -*-
"""Anotasi batas unit dari 20 halaman PDF sampel (sampel_halaman.csv).

Dibuat hanya dari gambar halaman (hal/*.png), tanpa melihat MD atau keluaran parser.
Setiap baris = satu unit yang AWALNYA tercetak di halaman itu.
  jenis : bab, bagian, pasal, ayat, rincian, butir_konsiderans, butir_dasar_hukum,
          pj_umum, pj_pasal, pj_unit (Ayat/Huruf/Angka di penjelasan)
  label : label seperti tercetak (tanda titik/titik dua di akhir dibuang)
  awal  : kata-kata pertama teks unit seperti tercetak ('' bila unit tidak punya teks sendiri)
  induk : label unit induk bila terlihat di halaman yang sama, selain itu ''
Baris jenis 'lanjutan' = teks di awal halaman yang masih milik unit dari halaman sebelumnya;
  label = label unit pemiliknya bila dapat dipastikan, '' bila tidak.
"""
import csv
from pathlib import Path

A = {}

A[('PERMA_6_Tahun_2019', 7)] = [
    ('lanjutan', '21', 'Aplikasi Direktorat Jenderal Bea dan Cukai dengan portal khusus', 'Pasal 1'),
    ('rincian', '22', 'Perekaman (Recordation) adalah kegiatan', 'Pasal 1'),
    ('rincian', '23', 'Panitera Pengganti adalah panitera', 'Pasal 1'),
    ('rincian', '24', 'Juru Sita adalah juru sita', 'Pasal 1'),
    ('rincian', '25', 'Pejabat Bea dan Cukai adalah', 'Pasal 1'),
    ('rincian', '26', 'Orang adalah orang perseorangan', 'Pasal 1'),
    ('rincian', '27', 'Pemberitahuan adalah pemberitahuan', 'Pasal 1'),
    ('rincian', '28', 'Hari adalah hari kerja', 'Pasal 1'),
    ('bab', 'BAB II', 'RUANG LINGKUP DAN SYARAT PENGAJUAN PERMOHONAN', ''),
    ('bagian', 'Bagian Kesatu', 'Ruang Lingkup', ''),
    ('pasal', 'Pasal 2', '', ''),
    ('ayat', '(1)', 'Ruang lingkup pengaturan dalam', 'Pasal 2'),
    ('ayat', '(2)', 'HKI sebagaimana dimaksud pada', 'Pasal 2'),
    ('rincian', 'a', 'merek dan indikasi geografis', '(2)'),
    ('rincian', 'b', 'hak cipta dan hak terkait', '(2)'),
    ('rincian', 'c', 'paten dan paten sederhana', '(2)'),
    ('rincian', 'd', 'desain industri', '(2)'),
    ('rincian', 'e', 'desain tata letak sirkuit terpadu', '(2)'),
]

A[('PERPRES_117_Tahun_2016', 5)] = [
    ('rincian', '13', 'Direktur Jenderal Hukum dan Perjanjian Internasional', ''),
    ('rincian', '14', 'Direktur Jenderal Administrasi Hukum Umum', ''),
    ('rincian', '15', 'Direktur Jenderal Imigrasi', ''),
    ('rincian', '16', 'Direktur Jenderal Politik dan Pemerintahan Umum', ''),
    ('rincian', '17', 'Direktur Jenderal Kependudukan dan Pencatatan Sipil', ''),
    ('rincian', '18', 'Jaksa Agung Muda Tindak Pidana Umum', ''),
    ('rincian', '19', 'Jaksa Agung Muda Tindak Pidana Khusus', ''),
    ('rincian', '20', 'Kepala Badan Reserse Kriminal', ''),
    ('rincian', '21', 'Kepala Densus 88 Anti Teror', ''),
    ('rincian', '22', 'Deputi III Bidang Kontra Intelijen', ''),
    ('rincian', '23', 'Deputi Penindakan dan Pembinaan Kemampuan', ''),
]

A[('PP_35_Tahun_2020_penjelasan', 7)] = [
    ('pj_unit', 'Angka 11', 'Cukup jelas', ''),
    ('pj_unit', 'Angka 12', '', ''),
] + [('pj_pasal', f'Pasal 44{h}', 'Cukup jelas', 'Angka 12') for h in 'IJKLMNOPQ'] + [
    ('pj_unit', 'Angka 13', '', ''),
    ('pj_pasal', 'Pasal 45', 'Cukup jelas', 'Angka 13'),
]

A[('UU_13_Tahun_2006', 15)] = [
    ('pj_unit', 'Huruf l', 'Yang dimaksud dengan nasihat hukum', ''),
    ('pj_unit', 'Huruf m', 'Yang dimaksud dengan biaya hidup sementara', ''),
    ('pj_unit', 'Ayat (2)', 'Yang dimaksud dengan kasus-kasus tertentu', ''),
    ('pj_pasal', 'Pasal 6', '', ''),
    ('pj_unit', 'Huruf a', 'Cukup jelas', 'Pasal 6'),
    ('pj_unit', 'Huruf b', 'Yang dimaksud dengan bantuan rehabilitasi psikososial', 'Pasal 6'),
    ('pj_pasal', 'Pasal 7', 'Cukup Jelas', ''),
    ('pj_pasal', 'Pasal 8', 'Cukup jelas', ''),
    ('pj_pasal', 'Pasal 9', '', ''),
    ('pj_unit', 'Ayat (1)', 'Yang dimaksud dengan ancaman sangat besar', 'Pasal 9'),
    ('pj_unit', 'Ayat (2)', 'Yang dimaksud dengan pejabat yang berwenang', 'Pasal 9'),
    ('pj_unit', 'Ayat (3)', 'Kehadiran pejabat ini untuk', 'Pasal 9'),
    ('pj_pasal', 'Pasal 10', '', ''),
    ('pj_unit', 'Ayat (1)', 'Yang dimaksud dengan pelapor', 'Pasal 10'),
    ('pj_unit', 'Ayat (2)', 'Cukup jelas', 'Pasal 10'),
]

A[('UU_16_Tahun_1997', 19)] = [
    ('pasal', 'Pasal 39', 'Setiap orang yang dengan sengaja', ''),
    ('pasal', 'Pasal 40', '', ''),
    ('ayat', '(1)', 'Tindak pidana sebagaimana dimaksud dalam Pasal 34', 'Pasal 40'),
    ('ayat', '(2)', 'Tindak pidana sebagaimana dimaksud dalam Pasal 35', 'Pasal 40'),
    ('bab', 'BAB XI', 'KETENTUAN PERALIHAN', ''),
    ('pasal', 'Pasal 41', 'Semua peraturan pelaksanaan Undang-undang Nomor 6', ''),
]

A[('UU_20_Tahun_2003', 22)] = [
    ('pj_unit', 'Ayat (2)', 'Cukup jelas', ''),
    ('pj_unit', 'Ayat (3)', 'Cukup jelas', ''),
    ('pj_pasal', 'Pasal 52', 'Cukup jelas', ''),
    ('pj_pasal', 'Pasal 53', '', ''),
    ('pj_unit', 'Ayat (1)', 'Badan hukum pendidikan dimaksudkan', 'Pasal 53'),
    ('pj_unit', 'Ayat (2)', 'Cukup jelas', 'Pasal 53'),
    ('pj_unit', 'Ayat (3)', 'Cukup jelas', 'Pasal 53'),
    ('pj_unit', 'Ayat (4)', 'Cukup jelas', 'Pasal 53'),
    # tercetak "Passal 54", menjorok di bawah Ayat (4) Pasal 53 (salah cetak)
    ('pj_pasal', 'Passal 54', 'Cukup jelas', ''),
    ('pj_pasal', 'Pasal 55', '', ''),
    ('pj_unit', 'Ayat (1)', 'Kekhasan satuan pendidikan', 'Pasal 55'),
    ('pj_unit', 'Ayat (2)', 'Cukup jelas', 'Pasal 55'),
    ('pj_unit', 'Ayat (3)', 'Cukup jelas', 'Pasal 55'),
    ('pj_unit', 'Ayat (4)', 'Cukup jelas', 'Pasal 55'),
    ('pj_unit', 'Ayat (5)', 'Cukup jelas', 'Pasal 55'),
    ('pj_pasal', 'Pasal 56', 'Cukup jelas', ''),
    ('pj_pasal', 'Pasal 57', 'Cukup jelas', ''),
    ('pj_pasal', 'Pasal 58', 'Cukup jelas', ''),
    ('pj_pasal', 'Pasal 59', 'Cukup jelas', ''),
    # tercetak "Pasal 50" di antara Pasal 59 dan Pasal 61 (salah cetak untuk Pasal 60)
    ('pj_pasal', 'Pasal 50', 'Cukup jelas', ''),
    ('pj_pasal', 'Pasal 61', 'Cukup jelas', ''),
    ('pj_pasal', 'Pasal 62', 'Cukup jelas', ''),
    ('pj_pasal', 'Pasal 63', 'Cukup jelas', ''),
    ('pj_pasal', 'Pasal 64', 'Cukup jelas', ''),
    ('pj_pasal', 'Pasal 65', '', ''),
    ('pj_unit', 'Ayat (1)', 'Peraturan perundang-undangan yang dimaksud', 'Pasal 65'),
    ('pj_unit', 'Ayat (2)', 'Pelaksanaan pendidikan agama sesuai', 'Pasal 65'),
    ('pj_unit', 'Ayat (3)', 'Cukup jelas', 'Pasal 65'),
]

A[('UU_22_Tahun_1961', 11)] = [
    ('pasal', 'Pasal 33', '', ''),
    ('ayat', '(1)', 'Peraturan Pemerintah dapat menetapkan ancaman', 'Pasal 33'),
    ('ayat', '(2)', 'Pimpinan Perguruan Tinggi Swasta yang', 'Pasal 33'),
    ('pasal', 'Pasal 34', '', ''),
    ('ayat', '(1)', 'Tindak pidana yang dimaksud dalam Pasal 10', 'Pasal 34'),
    ('ayat', '(2)', 'Tindakan pidana yang dimaksud dalam Pasal 33', 'Pasal 34'),
    ('bab', 'BAB IX', 'KETENTUAN PERALIHAN', ''),
    ('pasal', 'Pasal 35', 'Perguruan Tinggi Swasta yang sudah ada', ''),
    ('pasal', 'Pasal 36', 'Semua peraturan dan ketentuan tentang', ''),
    ('bab', 'BAB X', 'PENUTUP', ''),
    ('pasal', 'Pasal 37', 'Undang-undang ini mulai berlaku', ''),
]

A[('UU_22_Tahun_1961', 21)] = [
    ('lanjutan', '', 'Dalam hal ini Pimpinan Perguruan Tinggi mempunyai otonomi', ''),
    ('pj_pasal', 'Pasal 22', 'Lihat penjelasan pada Pasal 3', ''),
    ('pj_pasal', 'Pasal 23', 'Untuk menjaga supaya pertumbuhan', ''),
    ('pj_pasal', 'Pasal 24', 'Tidak memerlukan penjelasan', ''),
    ('pj_pasal', 'Pasal 25', 'Tidak memerlukan penjelasan', ''),
    ('pj_pasal', 'Pasal 26', 'Tidak memerlukan penjelasan', ''),
    ('pj_pasal', 'Pasal 27', '', ''),
    ('pj_unit', 'Ayat (5)', 'Ayat ini menunjuk kepada kemungkinan', 'Pasal 27'),
    ('pj_pasal', 'Pasal 28', 'Tidak memerlukan penjelasan', ''),
    ('pj_pasal', 'Pasal 29', 'Tidak memerlukan penjelasan', ''),
    ('pj_pasal', 'Pasal 30', 'Penggabungan dilakukan terutama', ''),
    ('pj_pasal', 'Pasal 31', 'Tidak memerlukan penjelasan', ''),
    ('pj_pasal', 'Pasal 32', 'Tidak memerlukan penjelasan', ''),
]

_huruf39 = ['pendidikan Pancasila', 'pendidikan agama', 'pendidikan kewarganegaraan',
            'bahasa Indonesia', 'membaca dan menulis', 'matematika (termasuk berhitung)',
            'pengantar sains dan teknologi', 'ilmu bumi', 'sejarah nasional dan sejarah umum',
            'kerajinan tangan dan kesenian', 'pendidikan jasmani', 'menggambar', 'bahasa Inggris']
A[('UU_2_Tahun_1989', 12)] = [
    ('pasal', 'Pasal 39', '', ''),
    ('ayat', '(1)', 'Isi kurikulum merupakan susunan', 'Pasal 39'),
    ('ayat', '(2)', 'Isi kurikulum setiap jenis', 'Pasal 39'),
    ('rincian', 'a', 'pendidikan Pancasila', '(2)'),
    ('rincian', 'b', 'pendidikan agama', '(2)'),
    ('rincian', 'c', 'pendidikan kewarganegaraan', '(2)'),
    ('ayat', '(3)', 'Isi kurikulum pendidikan dasar', 'Pasal 39'),
] + [('rincian', h, t, '(3)') for h, t in zip('abcdefghijklm', _huruf39)] + [
    ('ayat', '(4)', 'Pelaksanaan ketentuan sebagaimana dimaksud', 'Pasal 39'),
    ('bab', 'BAB X', 'HARI BELAJAR DAN LIBUR SEKOLAH', ''),
    ('pasal', 'Pasal 40', '', ''),
    ('ayat', '(1)', 'Jumlah sekurang-kurangnya hari belajar', 'Pasal 40'),
    ('ayat', '(2)', 'Hari-hari libur untuk satuan', 'Pasal 40'),
    ('ayat', '(3)', 'Satuan pendidikan yang diselenggarakan oleh masyarakat', 'Pasal 40'),
    ('bab', 'BAB XI', 'BAHASA PENGANTAR', ''),
    ('pasal', 'Pasal 41', 'Bahasa pengantar dalam pendidikan', ''),
]

A[('UU_2_Tahun_1989', 21)] = [
    ('pj_pasal', 'Pasal 6', 'Pasal ini memberikan pedoman', ''),
    ('pj_pasal', 'Pasal 7', 'Pendidikan nasional memberikan kesempatan', ''),
    ('pj_pasal', 'Pasal 8', '', ''),
    ('pj_unit', 'Ayat (1)', 'Pendidikan luar biasa adalah', 'Pasal 8'),
    ('pj_unit', 'Ayat (2)', 'Cukup jelas', 'Pasal 8'),
    ('pj_unit', 'Ayat (3)', 'Cukup jelas', 'Pasal 8'),
    ('pj_pasal', 'Pasal 9', '', ''),
    ('pj_unit', 'Ayat (1)', 'Satuan pendidikan dapat terwujud', 'Pasal 9'),
    ('pj_unit', 'Ayat (2)', 'Cukup jelas', 'Pasal 9'),
    ('pj_unit', 'Ayat (3)', 'Cukup jelas', 'Pasal 9'),
]

A[('UU_31_Tahun_2014_batang_tubuh', 2)] = [
    ('butir_konsiderans', 'd', 'bahwa berdasarkan pertimbangan sebagaimana', ''),
    ('butir_dasar_hukum', '1', 'Pasal 1 ayat (3), Pasal 5 ayat (1)', ''),
    ('butir_dasar_hukum', '2', 'Undang-Undang Nomor 8 Tahun 1981', ''),
    ('butir_dasar_hukum', '3', 'Undang-Undang Nomor 13 Tahun 2006', ''),
    ('pasal', 'Pasal I', 'Beberapa ketentuan dalam Undang-Undang Nomor 13', ''),
    ('rincian', '1', 'Ketentuan Pasal 1 diubah sehingga', 'Pasal I'),
    # di dalam kutipan perubahan
    ('pasal', 'Pasal 1', 'Dalam Undang-Undang ini yang dimaksud', ''),
    ('rincian', '1', 'Saksi adalah orang yang dapat', 'Pasal 1'),
    ('rincian', '2', 'Saksi Pelaku adalah tersangka', 'Pasal 1'),
]

A[('UU_32_Tahun_1964', 5)] = [
    # dua ayat di awal halaman: judul pasalnya ada di halaman sebelumnya
    ('ayat', '(1)', 'Ekspor barang yang berada di dalam wilayah', ''),
    ('ayat', '(2)', 'Penyerahan devisa kepada Dana Devisa', ''),
    ('pasal', 'Pasal 8', '', ''),
    ('ayat', '(1)', 'Barangsiapa hendak melakukan ekspor', 'Pasal 8'),
    ('ayat', '(2)', 'Kontrak-valuta termaksud dalam ayat (1)', 'Pasal 8'),
    ('ayat', '(3)', 'Pada waktu mengirimkan barang', 'Pasal 8'),
    ('pasal', 'Pasal 9', '', ''),
    ('ayat', '(1)', 'Barangsiapa telah mengekspor barang', 'Pasal 9'),
    ('rincian', 'a', 'menyerahkan dokumen yang dapat', '(1)'),
    ('rincian', 'b', 'menjual jumlah valuta asing', '(1)'),
    ('ayat', '(2)', 'Bank devisa berkewajiban untuk', 'Pasal 9'),
    ('pasal', 'Pasal 10', '', ''),
    ('ayat', '(1)', 'Pimpinan Biro mengingat petunjuk-petunjuk', 'Pasal 10'),
]

A[('UU_39_Tahun_2008', 2)] = [
    ('bab', 'BAB I', 'KETENTUAN UMUM', ''),
    ('pasal', 'Pasal 1', 'Dalam Undang-Undang ini yang dimaksud', ''),
    ('rincian', '1', 'Kementerian Negara yang selanjutnya', 'Pasal 1'),
    ('rincian', '2', 'Menteri Negara yang selanjutnya', 'Pasal 1'),
    ('rincian', '3', 'Urusan Pemerintahan adalah setiap', 'Pasal 1'),
    ('rincian', '4', 'Pembentukan Kementerian adalah pembentukan', 'Pasal 1'),
    ('rincian', '5', 'Pengubahan Kementerian adalah pengubahan', 'Pasal 1'),
    ('rincian', '6', 'Pembubaran Kementerian adalah menghapus', 'Pasal 1'),
    ('bab', 'BAB II', 'KEDUDUKAN DAN URUSAN PEMERINTAHAN', ''),
    ('bagian', 'Bagian Kesatu', 'Kedudukan', ''),
    ('pasal', 'Pasal 2', 'Kementerian berkedudukan di Ibu Kota', ''),
    ('pasal', 'Pasal 3', 'Kementerian berada di bawah', ''),
]

A[('UU_5_Tahun_1973', 1)] = [
    ('butir_konsiderans', 'a', 'bahwa dianggap perlu untuk mendudukkan', ''),
    ('butir_konsiderans', 'b', 'bahwa Undang-undang Nomor 17 Tahun 1965', ''),
    ('butir_konsiderans', 'c', 'bahwa berhubung dengan hal-hal', ''),
    ('butir_dasar_hukum', '1', 'Pasal 5, Pasal 70 dan Pasal 23', ''),
    ('butir_dasar_hukum', '2', 'Ketetapan Majelis Permusyawaratan Rakyat Nomor', ''),
]

A[('UU_6_Tahun_1999', 4)] = [
    ('pj_umum', 'UMUM', 'Dalam Pasal 37 Undang-Undang Dasar 1945', ''),
    ('pj_pasal', 'Pasal I', 'Cukup jelas', ''),
    ('pj_pasal', 'Pasal II', 'Cukup jelas', ''),
]

A[('UU_9_Tahun_2006', 9)] = [
    # dua ayat di awal halaman: judul pasalnya ada di halaman sebelumnya
    ('ayat', '(1)', 'Lembaga Penilaian Kesesuaian bertanggung jawab atas segala', ''),
    ('ayat', '(2)', 'Lembaga Penilaian Kesesuaian tidak bertanggung jawab', ''),
    ('pasal', 'Pasal 31', 'Ketentuan lebih lanjut mengenai persyaratan', ''),
    ('bagian', 'Bagian Kelima', 'Hubungan Kelembagaan Pusat dan Daerah', ''),
    ('pasal', 'Pasal 32', 'Urusan Pemerintah Pusat di bidang', ''),
    ('rincian', 'a', 'penyusunan kebijakan nasional', 'Pasal 32'),
    ('rincian', 'b', 'pengoordinasian antar sektor', 'Pasal 32'),
    ('rincian', 'c', 'pengoordinasian antara Sistem Resi Gudang', 'Pasal 32'),
    ('rincian', 'd', 'pengembangan standardisasi komoditas', 'Pasal 32'),
    ('rincian', 'e', 'pemberian kemudahan bagi sektor', 'Pasal 32'),
    ('rincian', 'f', 'penguatan kelembagaan Sistem Resi Gudang', 'Pasal 32'),
    ('pasal', 'Pasal 33', 'Urusan Pemerintah Daerah di bidang', ''),
    ('rincian', 'a', 'pembuatan kebijakan daerah', 'Pasal 33'),
    ('rincian', 'b', 'pengembangan komoditas unggulan', 'Pasal 33'),
    ('rincian', 'c', 'penguatan peran pelaku usaha', 'Pasal 33'),
    ('rincian', 'd', 'pemfasilitasan pengembangan pasar lelang', 'Pasal 33'),
    ('bagian', 'Bagian Keenam', 'Pusat Registrasi', ''),
    ('pasal', 'Pasal 34', '', ''),
    ('ayat', '(1)', 'Kegiatan sebagai Pusat Registrasi', 'Pasal 34'),
    ('ayat', '(2)', 'Ketentuan lebih lanjut mengenai Pusat Registrasi', 'Pasal 34'),
]

A[('UU_9_Tahun_2011', 3)] = [
    ('rincian', '8', 'Pengelola Gudang adalah pihak', 'Pasal 1'),
    ('rincian', '9', 'Hak Jaminan atas Resi Gudang', 'Pasal 1'),
    ('rincian', '10', 'Menteri adalah Menteri yang', 'Pasal 1'),
    ('rincian', '11', 'Badan Pengawas Sistem Resi Gudang', 'Pasal 1'),
    ('rincian', '12', 'Lembaga Penilaian Kesesuaian adalah lembaga', 'Pasal 1'),
    ('rincian', '13', 'Pusat Registrasi Resi Gudang', 'Pasal 1'),
    ('rincian', '14', 'Lembaga Jaminan Resi Gudang', 'Pasal 1'),
]

A[('UU_9_Tahun_2011', 8)] = [
    ('pasal', 'Pasal 37D', 'Lembaga Jaminan memiliki fungsi', ''),
    ('rincian', 'a', 'melindungi hak Pemegang Resi Gudang', 'Pasal 37D'),
    ('rincian', 'b', 'memelihara stabilitas dan integritas', 'Pasal 37D'),
    ('pasal', 'Pasal 37E', '', ''),
    ('ayat', '(1)', 'Dalam menjalankan fungsi sebagaimana dimaksud dalam Pasal 37D huruf a', 'Pasal 37E'),
    ('rincian', 'a', 'merumuskan dan menetapkan kebijakan pelaksanaan', '(1)'),
    ('rincian', 'b', 'melaksanakan penjaminan pengelolaan', '(1)'),
    ('ayat', '(2)', 'Dalam menjalankan fungsi sebagaimana dimaksud dalam Pasal 37D huruf b', 'Pasal 37E'),
    ('rincian', 'a', 'merumuskan dan menetapkan kebijakan dalam rangka', '(2)'),
    ('rincian', 'b', 'merumuskan, menetapkan, dan melaksanakan', '(2)'),
    ('rincian', 'c', 'melaksanakan penanganan Pengelola Gudang', '(2)'),
    ('pasal', 'Pasal 37F', '', ''),
    ('ayat', '(1)', 'Dalam rangka melaksanakan tugas', 'Pasal 37F'),
    ('rincian', 'a', 'menetapkan dan memungut kontribusi', '(1)'),
]

A[('UU_9_Tahun_2011', 12)] = [
    ('rincian', '11', 'Di antara Pasal 44 dan Pasal 45 disisipkan', 'Pasal I'),
    ('pasal', 'Pasal 44A', '', ''),
    ('ayat', '(1)', 'Urusan Sistem Resi Gudang yang', 'Pasal 44A'),
    ('ayat', '(2)', 'Sebelum Lembaga Jaminan dibentuk', 'Pasal 44A'),
    ('ayat', '(3)', 'Persyaratan dan tata cara penetapan', 'Pasal 44A'),
    ('ayat', '(4)', 'Dengan berlakunya Undang-Undang ini, segala', 'Pasal 44A'),
    ('pasal', 'Pasal II', '', ''),
    ('rincian', '1', 'Pada saat Undang-Undang ini mulai berlaku', 'Pasal II'),
    ('rincian', '2', 'Semua peraturan perundang-undangan yang diperlukan', 'Pasal II'),
    ('rincian', '3', 'Undang-Undang ini mulai berlaku pada tanggal', 'Pasal II'),
]

A[('UU_9_Tahun_2011', 19)] = [
    ('pj_unit', 'Huruf g', 'Yang dimaksud dengan pihak lain', ''),
    ('pj_unit', 'Huruf h', 'Cukup jelas', ''),
    ('pj_unit', 'Ayat (2)', 'Cukup jelas', ''),
    ('pj_unit', 'Ayat (3)', 'Cukup jelas', ''),
    ('pj_pasal', 'Pasal 37G', '', ''),
    ('pj_unit', 'Ayat (1)', 'Yang dimaksud dengan pihak lain', 'Pasal 37G'),
    ('pj_unit', 'Ayat (2)', 'Cukup jelas', 'Pasal 37G'),
    ('pj_unit', 'Ayat (3)', 'Cukup jelas', 'Pasal 37G'),
    ('pj_pasal', 'Pasal 37H', 'Cukup jelas', ''),
    ('pj_pasal', 'Pasal 37I', 'Cukup jelas', ''),
    ('pj_unit', 'Angka 8', '', ''),
    ('pj_pasal', 'Pasal 40', 'Cukup jelas', 'Angka 8'),
    ('pj_unit', 'Angka 9', '', ''),
    ('pj_pasal', 'Pasal 40A', 'Cukup jelas', 'Angka 9'),
    ('pj_unit', 'Angka 10', '', ''),
    ('pj_pasal', 'Pasal 42A', 'Cukup jelas', 'Angka 10'),
    ('pj_unit', 'Angka 11', '', ''),
    ('pj_pasal', 'Pasal 44A', 'Cukup jelas', 'Angka 11'),
    ('pj_pasal', 'Pasal II', 'Cukup jelas', ''),
]


def main():
    keluar = Path(__file__).with_name('anotasi_batas.csv')
    n = 0
    with open(keluar, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['no', 'berkas', 'halaman', 'urut', 'jenis', 'label', 'awal', 'induk'])
        for (berkas, hal), baris in A.items():
            for i, (jenis, label, awal, induk) in enumerate(baris, 1):
                n += 1
                w.writerow([n, berkas, hal, i, jenis, label, awal, induk])
    print('halaman:', len(A), 'baris:', n)


if __name__ == '__main__':
    main()
