"""Rend les pages d'une fiche image/PDF scanné en PNG pour lecture visuelle. Usage: python rendre.py <fichier> <dossier_sortie> [dpi]"""
import sys, os, fitz
f, out = sys.argv[1], sys.argv[2]; dpi = int(sys.argv[3]) if len(sys.argv) > 3 else 110
os.makedirs(out, exist_ok=True)
e = os.path.splitext(f)[1].lower()
if e == ".pdf":
    d = fitz.open(f)
    for k, p in enumerate(d):
        p.get_pixmap(dpi=dpi).save(os.path.join(out, "p%02d.png" % (k + 1)))
    print(len(d), "pages ->", out)
else:
    print("image directe, la lire avec Read :", f)
