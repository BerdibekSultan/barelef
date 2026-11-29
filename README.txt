ЖАҢА НҰСҚА: барлық сурет/видео папкалардан автоматты алынады

Репозиторийдің түбіріне салыңыз (ескі index.html мен gallery.js-ті ауыстырыңыз):
  index.html, gallery.js, scripts/build_manifest.py, .github/workflows/gallery.yml, gallery/

Жұмыстар (автоматты шығады):
  gallery/barelief/         барельеф суреттері
  gallery/rospis/           роспись суреттері
  gallery/barelief-video/   барельеф видеолары
  gallery/rospis-video/     роспись видеолары
  (jpg, jpeg, png, webp, avif, gif / mp4, webm, m4v)

Жеке файлдар (қаласаңыз, аттары дәл осындай болуы керек):
  site/portrait.jpg   басты беттегі портрет (болмаса — жасырылады)
  site/logo.jpg       жоғарғы мәзірдегі логотип (болмаса — жасырылады)
  site/author.mp4     «Сұлтан өз жұмысының алдында» видеосы (болмаса — жасырылады)

Тақырыптар: файл атынан алынады; екі тілде жазу үшін gallery/captions.json:
  {"tree-of-life.jpg": {"kk": "Өмір ағашы", "ru": "Древо жизни"}}

Енді керек емес (реподан өшіруге болады): img/, video/, js/relief3d.js, thumb.jpg
Бір реттік баптау: Settings -> Actions -> General -> Workflow permissions -> Read and write.
