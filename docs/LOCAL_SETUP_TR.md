# Yerel Kurulum (Türkçe)

## Gereksinimler

- Python 3.11 veya üzeri
- SQLite FTS5 desteği
- Windows, macOS veya Linux

## Windows PowerShell

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
Copy-Item .env.example .env
```

Birinci terminal:

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

İkinci terminal:

```powershell
streamlit run app/streamlit_app.py
```

Arayüz: http://localhost:8501  
API: http://localhost:8000  
API dokümantasyonu: http://localhost:8000/docs

## macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e ".[dev]"
cp .env.example .env
```

API ve Streamlit komutlarını iki ayrı terminalde çalıştır.

## Test

```bash
pytest -q
```

## LLM olmadan çalışma

`OPENAI_API_KEY` boş bırakılabilir. Bu durumda belge yükleme, indeksleme ve arama çalışır. Soru-cevap ekranı ilgili kaynak parçalarını gösterir; üretilmiş AI yanıtı gibi sunmaz.

## Önemli güvenlik notu

Bu sürümde kullanıcı girişi ve çok kullanıcılı yetkilendirme bulunmaz. Uygulamayı yalnızca kendi bilgisayarında veya güvenilir, kimlik doğrulamalı bir ağ arkasında çalıştır. Gerçek/gizli belgeleri herkese açık sunucuya yükleme.
