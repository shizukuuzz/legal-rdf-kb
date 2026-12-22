# Contoh sebelum dan sesudah (UU_31_Tahun_2014, penjelasan pasal demi pasal, baris GT 513-518)

Sebelum (keluaran konversi otomatis):
```
#### Pasal I
Angka 1
Pasal 1
Cukup jelas.
Angka 2
```
Sesudah (MD terverifikasi, masukan parser):
```
##### Pasal I
**Angka 1**
> ##### Pasal 1
> Cukup jelas.
**Angka 2**
```
