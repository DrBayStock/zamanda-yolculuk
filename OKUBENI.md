<div align="center">

<img src="simge.png" width="96" alt="">

# Zamanda Yolculuk

### Zamanda Yolculuk ile 21. yüzyıldaki sisteminizi 20. yüzyılla, 1992 yılı ile tanıştırın.

**Yeni nesil sistem, eski nesil görünüm.**

Linux için Windows 3.1 havasında, sıfırdan yapılmış yeni bir masaüstü.

[English](README.md) · **Türkçe**

![Lisans](https://img.shields.io/badge/lisans-GPL--3.0-000080)
![Sürüm](https://img.shields.io/badge/s%C3%BCr%C3%BCm-1.15-008080)
![Denendi](https://img.shields.io/badge/denendi-Fedora%2045-808080)

![Programlar açıkken Zamanda Yolculuk](resim/programlar-tr.png)

</div>

## 1992 geri döndü. Bu sefer Wi-Fi'si var.

**Başlat düğmesi yok. Görev çubuğu yok. Ekranın köşesinden fırlayan bildirim de yok.**
Gri pencereler, lacivert başlıklar, piksel simgeler ve sessizce bekleyen programlar var.
Altında ise bugünün bilgisayarı çalışıyor.

## Tanıdık masaüstü, bugünkü bilgisayar

![Masaüstü](resim/masaustu-tr.png)

Temel Uygulamalar, Donatılar, Oyunlar ve Denetim Masası program grupları olarak masaüstünde durur.
Bilgisayarınızda kurulu programlar da kendi simgeleriyle buraya gelir.

| 1992'den kalan | Bugünden gelen |
|---|---|
| Program grupları | Wayland, X11 programları için XWayland |
| Dosya Yöneticisi, sürücü harfleri | USB bellek, telefon, ağ paylaşımları |
| Denetim Masası | Wi-Fi, Bluetooth, VPN, ikinci ekran |
| Kum saati ve bip sesi | Flatpak ve sistem güncellemeleri |
| Şifre penceresi | Kilit ekranı, tepsi simgeleri, çoklu masaüstü |

## Kutudan programlarıyla çıkar

- **Yazı:** Word belgesi açar ve kaydeder, PDF yapar
- **Çizim:** katmanlı resim programı
- **Dosya Yöneticisi, Uçbirim, Notlar, Takvim, Saat, Hesap makinesi**
- **Müzik Çalar, Video Oynatıcı, İnternet Radyosu, Ses Kaydedici**
- **Ekran Görüntüsü:** resim ve video
- **Yedekleme, Disk Yöneticisi, Güncellemeler**

## Ve elbette oyunlar

![Solitaire, Mayın tarlası, Yılan ve Piyano](resim/oyunlar-tr.png)

Solitaire. Mayın tarlası. Yılan. Bir de piyano. Öğle arası hiç bitmesin diye.

## 1992'de karanlık tema yoktu. Şimdi var.

![Koyu renkler](resim/renkler-tr.png)

Pencerelerin içi, başlık çubukları, düğmeler, klasörler ve kaydırma çubukları ayrı ayrı boyanır.
Her programa başka bir renk de verebilirsiniz.

## 71 dil

**68 dilde tam:** Türkçe, İngilizce, Almanca, Fransızca, İspanyolca, Portekizce, İtalyanca, Felemenkçe, Lehçe, Rusça, Ukraynaca, Azerbaycan Türkçesi, İsveççe, Norveççe, Danca, Fince, Estonca, Çekçe, Slovakça, Macarca, Romence, Hırvatça, Boşnakça, Sırpça, Slovence, Makedonca, Bulgarca, Yunanca, Litvanca, Letonca, Katalanca, Galiçyaca, Afrikanca, Özbekçe, Kazakça, Kırgızca, Farsça, İbranice, Belarusça, İzlandaca, Baskça, Galce, İrlandaca, Svahili, Hintçe, Urduca, Marathi, Nepalce, Gürcüce, Ermenice, Moğolca, Bengalce, Guceratça, Pencapça, Tamilce, Teluguca, Malayalamca, Seylanca, Tayca, Zuluca, Vietnamca, Filipince, Endonezce, Malayca, Arapça, Çince, Japonca ve Korece.

Öteki 3 dil kısmen çevrildi, kalan yazılar İngilizce görünür. Çevirileri henüz o dili ana dili olarak konuşan biri kontrol etmedi, düzeltme gönderirseniz seviniriz.

---

> Yalnız **Fedora 45**'te test edildi. Başka Linux'larda çalışabilir ama denenmedi. Kurmadan önce yedeğinizi alın,
> eski masaüstünüzü (KDE, GNOME…) silmeyin.

İşletim sistemi değil, bir masaüstüdür: Linux'unuzun üstüne kurulur, isterseniz kaldırılır. İki türlü açılır:

- **Kendi oturumu:** Giriş ekranında "Zamanda Yolculuk" seçilir.
- **Pencere içinde:** KDE ya da GNOME açıkken uygulama menüsünden.

KDE ve GNOME ayarlarına dokunmaz.

## Kurmak ve güncellemek

    git clone https://github.com/DrBayStock/zamanda-yolculuk-time-travel
    cd zamanda-yolculuk-time-travel
    bash kur.sh

Parolanı sorar. Bitince oturumu kapat ve giriş ekranındaki listeden "Zamanda Yolculuk"u seç.

Program `/opt/zamanda-yolculuk` içine kurulur ve bilgisayardaki bütün kullanıcılar kullanabilir.
Kurulum bitince bu klasör gerekmez, silinebilir. Güncellemek için yeni sürümün `kur.sh` dosyasını
çalıştır ya da Güncellemeler, "Bu programın sürümü…" içinden paketi seç.

**Yalnız Fedora'da denendi.** Kurulum betiğinde Debian/Ubuntu/Mint, Arch/Manjaro ve openSUSE için de komutlar var
(eksik paketleri o Linux'un kendi paket yöneticisiyle kurar), ama bunlar gerçek bir bilgisayarda denenmedi.
Denersen sonucu "Issues" bölümüne yaz. Başkasına paket vermek için: Güncellemeler, "Bu programın sürümü…", "Paket yap".

## Dil

İlk açılışta bilgisayarın dilini alır. Değiştirmek için: Denetim Masası, Dil. 68 dil tamdır (liste yukarıda).
Öteki 3 dilde menüler, program adları ve sık görülen yazılar çevrilidir, kalanı İngilizce görünür. Eksikleri tamamlamak için `arayuz/dil/` içindeki dosyaya satır eklemek yeter:
solda Türkçesi, sağda çevirisi durur.

## Tuşlar (kendi oturumunda)

| Tuş | Ne yapar |
|---|---|
| Süper | Masaüstünü gösterir, bir daha basınca pencereler geri gelir |
| Alt+Tab | Pencereler arasında geçer |
| Alt+F4, sol üst kutuya çift tık | Pencereyi kapatır |
| Süper+E | Dosya Yöneticisi |
| Ctrl+Alt+T | Uçbirim |
| Alt+F2 ya da Süper+R | Çalıştır |
| Süper+F | Ara: bütün bilgisayarda dosya, program ve ayar |
| Süper+K | Ekran klavyesi |
| Süper+Z | Büyüteç (Süper+Alt+Yukarı, Süper+Alt+Aşağı ile ayarlanır) |
| Ctrl+Alt+1 ... 9 | Kendi makroların (Makro Kaydedici) |
| Alt+Shift | Öteki klavye düzeni (Klavye ayarında ikinci düzen seçiliyse) |
| Ctrl+Alt+Delete | Menü: Arka Plan İşlemleri, öndeki programı zorla kapat |
| Süper+V | Pano (son kopyaladıkların) |
| Ctrl+Z | Masaüstünde ya da Dosya Yöneticisi'nde son işi geri alır |
| Oynat, durdur, sonraki, önceki tuşları | Müzik Çalar, tarayıcı, Spotify gibi çalan program |
| Print Screen | Bütün ekranın görüntüsü (Resimler klasörüne ve panoya) |
| Shift+Print Screen | Fareyle seçtiğin alanın görüntüsü |
| Süper+Shift+Print Screen | Süren ekran videosunu bitirir |
| Süper+Sol, Süper+Sağ | Pencereyi ekranın yarısına yaslar |
| Süper+Yukarı, Süper+Aşağı | Pencereyi büyütür, küçültür |
| Süper+1, 2, 3, 4 | Masaüstü değiştirir (sayısı: Denetim Masası, Fare hızı) |
| Süper+Shift+1, 2, 3, 4 | Pencereyi o masaüstüne gönderir |
| Ctrl+Alt+Delete | Acil menü: Uçbirim, Masaüstünü yeniden aç, Oturumu kapat |

## Bir şey ters giderse

1. Ctrl+Alt+Delete, "Oturumu kapat".
2. Olmazsa Ctrl+Alt+F3, kullanıcı adı ve parola, sonra: `loginctl terminate-user $USER`
3. Giriş ekranında KDE'yi seç. Hata kaydı: `~/.local/share/zamanda-yolculuk/oturum.log`

## Kaldırmak

    zamanda-yolculuk kaldir

Ayarların `~/.local/share/zamanda-yolculuk` içinde durur, istersen onu da silersin.

## Donatılar

- **Yazı:** biçimli belge. Resim, tablo, bul ve değiştir. Word (.docx) açar ve kaydeder, PDF yapar.
  Karmaşık Word belgeleri açılırken sadeleşir.
- **Kartoteks:** kişiler. Doğum gününde bildirim düşer. Telefondan alınan .vcf dosyasını açar.
- **Ses Kaydedici:** kaydeder, keser, WAV, MP3 ya da OGG olarak saklar.
- **Karakter Tablosu:** emoji ve özel işaretler, Türkçe arama.
- **Çizim:** katman, yazı, resim açma, PNG ve JPEG. **Notlar:** sekmeler, bul ve değiştir.
- **Hesap makinesi:** bilimsel, birim ve döviz (Merkez Bankası kuru). **İnternet Radyosu:** radio-browser.info listesi.
- **Ekran Görüntüsü:** resim ve video.

Yazdıkların kendiliğinden kaydolur, yeri: `~/.local/share/zamanda-yolculuk/kayit`

## Yedekleme

Denetim Masası, Yedekleme. Ayarların, notların, Yazı belgelerin ve çizimin tek dosyada yedeklenir.
"Klasör yedekle" ya da Dosya Yöneticisi'nde sağ tık, "Yedekle": seçtiğin klasörü istediğin yere zip olarak koyar.
Yalnız sen basınca çalışır. Geri yüklerken eskisinin üstüne yazılmaz.
Yedekler "Yedek geçmişi"nde durur. Disk bozulmasına karşı arada "Dışa aktar" ile başka bir yere de koy.

## Açılış ekranı

Denetim Masası, Açılış ekranı: kendi resmin, videon ve sesin.

## Program kaldırma

Kurulu programa sağ tık, "Bilgisayardan kaldır…". Sistem parolanı sorar. Sistemin parçası olanlar
ve başka programların ihtiyaç duydukları kaldırılmaz.

## Dosya Yöneticisi

Windows 3.1'deki File Manager düzeninde, gerçek dosyalarla çalışır. Sil dediklerin çöp
kutusuna gider, kalıcı silme yoktur. Aynı adda dosya varsa önce sorar. F7 taşır, F8 kopyalar.
Dolphin ile aynı anda kullanabilirsin.

## Masaüstü klasörün

`~/Masaüstü` içindeki kısayollar, dosyalar ve klasörler masaüstünün sağında durur; KDE'de
ve Cinnamon'da gördüğün simgelerin aynısıdır. Dosyalar yalnız okunur, taşınmaz ve silinmez.
Gizlemek için: boş yere sağ tık, Görünüm, "Masaüstü klasörümü göster".

## Kısayollar ve taşıma

Bir programa ya da ayara sağ tık: "Şuraya taşı" ile taşı, "Kısayol oluştur" ile kısayolunu
masaüstüne ya da bir klasöre koy. Sürükleyip masaüstüne bırakmak taşır, Ctrl ile sürüklemek
kısayol yapar. Ayarlar yerinden oynamaz, onların yalnız kısayolu olur.

Sistem uygulamaları çöpe atılamaz, yalnız kısayolları silinir.
Bir şey silinirken "Emin misiniz?" diye sorulur. "Seçimimi hatırla" işaretlenirse o tür silmeler,
program kapatılıp açılana kadar yeniden sorulmaz.

## Kendi oturumunun ayarları

Denetim Masası'nda: Ekran (çözünürlük, yenileme, ölçek, ikinci ekranın yeri; 15 saniyede onaylamazsan
eskisine döner), Klavye (düzen, ikinci düzen, tekrar hızı), Kilit ve uyku, Yazıcılar.
Oturum açılınca kullanıcı adı ve şifre penceresi çıkar (`gtklock` kuruluysa); Kilit ve uyku'dan kapatılır.
Dokunmazsan ekran 10 dakikada kapanır, 15 dakikada kilitlenir; Kilit ve uyku'dan değişir.
Pencere içinde açtığında bunları KDE yönetir, bu ayarlar kapalıdır.

Açılışta başlayacak programlar: Arka Plan İşlemleri, Açılış.
Tepsi simgeleri (Discord, Steam gibi): Açık Arka Plan Uygulamaları, Tepside bekleyenler.
Pano yalnız bellekte durur, diske yazılmaz; parola yöneticilerinin gizli kopyaları alınmaz.
Alarm ve takvim hatırlatmaları bilgisayar ve oturum açıkken çalışır.

## Güncellemeler

Denetim Masası, Güncellemeler: sistem paketlerini (dnf, apt, pacman, zypper) ve Flatpak'ı günceller.
Arch ve Tumbleweed'de sistem tek tek değil, bütün olarak güncellenir.
Sistem parolanı sorar. Pencereyi kapatsan da arkada sürer, bitince bildirim gelir. Kendi oturumunda günde bir bakar.

## Disk ve bellek biçimlendirme

Denetim Masası, Disk Yöneticisi bütün diskleri ve bölümlerini gösterir. Bellek için Dosya
Yöneticisi'nde sürücü düğmesine sağ tık da olur. Biçimlendirme her şeyi geri dönüşsüz siler.
Onay için verdiğin yeni adı bir kez daha yazman istenir. Adın uzunluğunu biçim belirler:
exFAT ve FAT32 11, ext4 16, NTFS 32, btrfs 255 harf. Fedora'nın kullandığı bölümler ile
açılış ve kurtarma bölümleri biçimlendirilemez.

## Telefon

Kabloyla tak, kilidini aç, telefonun bildiriminden "Dosya aktarımı"nı seç. Dosya Yöneticisi'nde
sürücü olarak görünür. Telefonda çöp kutusu olmadığı için oradaki dosyalar buradan silinemez.

## İkinci ekran

Duvar, saat ve masaüstü simgelerin orada da durur. Gruplar ana ekrandadır.

## Tanı

Her yeni sürümde ilk girişten 25 saniye sonra oturumun sağlık notu `~/.local/share/zamanda-yolculuk/tani.txt` dosyasına
yazılır. İnternete gitmez. İstemezsen `oturum/labwc/autostart` içindeki tani.sh satırını sil.

## Dosyalar

- `dosyalar.py` Dosya Yöneticisi'nin dosya işlemleri
- `zaman.py` pencere ve köprü, `programlar.py` kurulu programlar, `sistem.py` ses, Wi-Fi,
  Bluetooth, pil, kapatma, `pencereler.py` açık pencereler
- `gunluk.py` mikrofon, Bluetooth, arama, makro
- `yeni.py` ağ, saat, varsayılanlar, program kaldırma, ekran videosu, kurlar, radyo
- `guncelle.py` güncellemeler, `bicim.py` bellek biçimlendirme
- `ucbirim.py` gerçek uçbirim, `tepsi.py` tepsi simgeleri
- `oturum/` giriş, tuşlar (`labwc/rc.xml`) ve pencere çerçevesi
- `arayuz/` arayüz ve yazı tipleri (Pixelify Sans ve DM Mono, SIL Open Font License),
  uçbirim çizimi (`arayuz/xterm`, xterm.js, MIT)

## Lisans

Program GPL-3.0 ile dağıtılır (`LICENSE`). Yazı tiplerinin ve xterm.js'in lisansları kendi klasörlerindedir.

Bu proje Microsoft ile bağlantılı değildir. Windows, Microsoft'un tescilli markasıdır. Simgeler ve sesler
bu proje için yapıldı, Microsoft'un dosyaları kullanılmadı.
