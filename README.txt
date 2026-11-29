ЖАҢА СУРЕТ/ВИДЕО ҚОСУ (автоматты)

Репозиторийге қосылатын/ауыстырылатын файлдар (сайт түбірінде):
  index.html                       (ауыстырылады)
  gallery.js                       (жаңа)
  scripts/build_manifest.py        (жаңа)
  .github/workflows/gallery.yml    (жаңа)
  gallery/manifest.json + gallery/*/.gitkeep   (жаңа)

Жаңа файл қосу — тек осы папкаларға салыңыз:
  gallery/barelief/         барельеф суреттері  -> «Барельеф» портфолиосы
  gallery/rospis/           роспись суреттері   -> «Роспись» портфолиосы
  gallery/barelief-video/   барельеф видеолары  -> «Барельеф» видео
  gallery/rospis-video/     роспись видеолары   -> «Роспись» видео
Форматтар: jpg, jpeg, png, webp, avif, gif / mp4, webm, m4v.
Файл GitHub-қа жүктелген соң Action манифестті жаңартады, 1-2 минутта сайтта шығады.

Тақырып (подпись): файл атынан алынады («tree-of-life.jpg» -> «Tree of life»).
Екі тілде жазғыңыз келсе, gallery/captions.json жасаңыз:
  {"tree-of-life.jpg": {"kk": "Өмір ағашы", "ru": "Древо жизни"}}

Бір реттік баптау: GitHub -> Settings -> Actions -> General -> Workflow permissions -> "Read and write permissions".
Видео мен суреттің әр файлы 100 МБ-тан кіші болуы керек (GitHub шегі).
