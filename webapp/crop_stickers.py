from PIL import Image

sheet = Image.open('assets/stickers_sheet.png')
w, h = sheet.size

# Converse is left side, middle
sticker1 = sheet.crop((0, int(h*0.4), int(w*0.5), int(h*0.65)))
sticker1.save('assets/sticker_1.png', 'PNG')

# Thrasher Pentagram is bottom right
sticker2 = sheet.crop((int(w*0.5), int(h*0.7), w, h))
sticker2.save('assets/sticker_2.png', 'PNG')
