# Transformator Optimizasyon Web Uygulamasi

Flask tabanli transformator tasarim optimizasyon araci.

## Kurulum

```bash
cd D:\Documents_D\Python\Tx_Optimization\webapp
pip install flask flask-sqlalchemy pandas numpy openpyxl
```

## Calistirma

```bash
python run.py
```

Tarayicida ac: **http://127.0.0.1:5000**

## Ozellikler

### 1. Transformator Parametreleri
4 gruplu form ile veri girisi:
- **Grup 1:** Spesifikasyonlar (Guc, Gerilim, Frekans, Empedans)
- **Grup 2:** Kayip Limitleri (Yuk kaybi, Bosta kayip)
- **Grup 3:** Sicaklik Limitleri (Ortam, Sargi, Yag sicakliklari)
- **Grup 4:** Malzeme Secimi (Iletken tipi, Nuve malzemesi)

### 2. Ayarlar Sayfalari
- **Malzeme Fiyatlari:** Iletken, izolasyon ve diger malzeme fiyatlari
- **Nuve Malzemeleri:** CRGO ve JGSE serileri, kayip egrileri
- **Hesaplama Sabitleri:** Limitler, izolasyon, iletken ozellikleri
- **Yapisal Parametreler:** Um degerine gore degisen parametreler
- **Tarama Araliklari:** Optimizasyon tarama sinirlari

### 3. Excel Yukleme
Toplu parametre girisi icin Excel dosyasi yukleme destegi.

### 4. Optimizasyon
- Ilerleme takibi ile gercek zamanli optimizasyon
- Numba JIT ile hizlandirilmis hesaplamalar
- Coklu tasarim karsilastirmasi

### 5. Sonuc Goruntuleme
- Detayli sonuc tablolari
- Maliyet ve kayip grafikleri (Chart.js)
- CSV ve Excel indirme
- Sonuc karsilastirma

## Proje Yapisi

```
webapp/
├── run.py                      # Uygulama baslatici
├── config.py                   # Flask yapilandirmasi
├── requirements.txt            # Bagimliliklar
├── app/
│   ├── __init__.py            # Flask app factory
│   ├── models/
│   │   ├── __init__.py
│   │   ├── transformer.py     # TransformerSpec modeli
│   │   ├── settings.py        # Ayar modelleri
│   │   ├── results.py         # OptimizationResult modeli
│   │   └── defaults.py        # Varsayilan degerler
│   ├── routes/
│   │   ├── main.py            # Ana sayfa
│   │   ├── parameters.py      # Transformator CRUD
│   │   ├── settings.py        # Ayar sayfalari
│   │   ├── optimize.py        # Optimizasyon API
│   │   └── results.py         # Sonuc goruntuleme
│   ├── services/
│   │   └── optimizer.py       # Optimizasyon motoru
│   ├── templates/
│   │   ├── base.html          # Ana layout
│   │   ├── index.html         # Dashboard
│   │   ├── parameters/        # Parametre formlari
│   │   ├── settings/          # Ayar sayfalari
│   │   ├── optimize/          # Optimizasyon sayfasi
│   │   └── results/           # Sonuc sayfalari
│   └── static/                # CSS, JS dosyalari
└── instance/
    └── tx_optimizer.db        # SQLite veritabani
```

## Veritabani Modelleri

| Model | Aciklama |
|-------|----------|
| TransformerSpec | Transformator spesifikasyonlari (Grup 1-4) |
| MaterialPrice | Malzeme fiyatlari |
| CoreMaterial | Nuve malzemeleri ve kayip egrileri |
| CalculationConstant | Hesaplama sabitleri |
| StructuralParam | Yapisal parametreler (Um'ye gore) |
| ScanRange | Tarama araliklari |
| OptimizationResult | Optimizasyon sonuclari |

## Teknolojiler

- **Backend:** Flask, Flask-SQLAlchemy, SQLite
- **Frontend:** Bootstrap 5, Bootstrap Icons, Chart.js
- **Hesaplama:** NumPy, Pandas, Numba JIT
- **Dosya Isleme:** OpenPyXL (Excel)

## Notlar

- Varsayilan degerler ilk calistirmada otomatik yuklenir
- CSV dosyalari Turkce locale icin `;` ayirici ve `,` ondalik kullanir
- Debug modu aktif (uretim icin kapatilmali)
