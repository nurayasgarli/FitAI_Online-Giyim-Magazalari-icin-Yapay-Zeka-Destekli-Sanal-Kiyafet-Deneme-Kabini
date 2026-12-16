# FitAI — 7. Hafta MVP İster Durum Tablosu

| İster ID | İster Tanımı | İlgili Modül / Dosya | Durum | Test ve Canlı Demo Notu |
| :--- | :--- | :--- | :--- | :--- |
| REQ-01 | Kadın ve erkek koleksiyonu vitrini ve kategori filtreleme | `frontend/app.py` | Tamamlandı | Kadın ve erkek temaları, kategori filtreleri çalışıyor |
| REQ-02 | Kullanıcı fotoğrafı yükleme ve ön işleme (gürültü azaltma, boyutlandırma) | `frontend/app.py` (`preprocess_image`) | Tamamlandı | `512x768` çözünürlük ve kontrast ayarı aktif |
| REQ-03 | Boy ve kilo bilgisine göre otomatik beden önerisi (`XS`–`XL`) | `frontend/app.py` (`recommend_size`) | Tamamlandı | Cinsiyet ve kilo aralığına göre dinamik hesaplanıyor |
| REQ-04 | Üst, alt ve takım/elbise kategorilerinin AI servisine eşlenmesi | `frontend/app.py` (`map_garment_type_to_api`) | Tamamlandı | `top`, `bottom`, `dress` eşlemeleri doğrulandı |
| REQ-05 | FastAPI backend üzerinden `fal.ai` sanal kıyafet giydirme entegrasyonu | `backend/app/main.py`, `tryon_service.py` | Tamamlandı | Uçtan uca görsel üretimi ve süre ölçümü çalışıyor |
| REQ-06 | Sanal deneme sonuçlarının SQLite veritabanına kaydedilmesi ve listelenmesi | `backend/app/database.py`, `models.py` | Tamamlandı | *Kayıtlı Denemeler* sekmesinden geçmiş görüntüleniyor |
| REQ-07 | API anahtarı (`X-API-Key`) ile temel yetkilendirme kontrolü | `backend/app/auth.py`, `frontend/app.py` | Tamamlandı | Geçersiz anahtarda yetki hatası döndürülüyor |
| REQ-08 | Sürpriz girdi ve hata durumlarının sistem çökmeden yönetilmesi | `frontend/app.py`, `backend/app/schemas.py` | Test Edildi | Bozuk görsel, eksik dosya ve API hataları yakalanıyor |
| REQ-09 | Görüntü işleme parametre karşılaştırması ve hata analizi ekranı | `frontend/app.py` (*Model Analizleri*) | Tamamlandı | 3 farklı ön işleme deneyi ve hata analizi raporu aktif |