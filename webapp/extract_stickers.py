from PIL import Image
import sys

def process(img):
    img = img.convert("RGBA")
    datas = img.getdata()
    newData = []
    for item in datas:
        avg = (item[0] + item[1] + item[2]) / 3
        # Remove anything light (white border + grey bg)
        if avg > 170:
            newData.append((255, 255, 255, 0))
        elif avg > 100:
            alpha = int(255 - ((avg - 100) / 70) * 255)
            newData.append((item[0], item[1], item[2], max(0, min(255, alpha))))
        else:
            newData.append(item)
    img.putdata(newData)
    return img

sheet_path = 'C:/Users/user/.gemini/antigravity-ide/brain/e5481c69-def1-4004-b3f2-11367d82c101/media__1784754365880.jpg'
try:
    sheet = Image.open(sheet_path)
except:
    sheet = Image.open('assets/stickers_sheet.png') # fallback

w, h = sheet.size

# NY Logo: top-left (0, 10%, 45%, 40%)
process(sheet.crop((0, int(h*0.1), int(w*0.45), int(h*0.4)))).save('assets/st_ny.png', 'PNG')

# Parental Advisory: middle-right (50%, 25%, 100%, 45%)
process(sheet.crop((int(w*0.5), int(h*0.25), w, int(h*0.45)))).save('assets/st_pa.png', 'PNG')

# Monster: top-right (50%, 0%, 100%, 25%)
process(sheet.crop((int(w*0.5), 0, w, int(h*0.25)))).save('assets/st_monster.png', 'PNG')

# DC: bottom-left (0%, 60%, 50%, 80%)
process(sheet.crop((0, int(h*0.6), int(w*0.5), int(h*0.8)))).save('assets/st_dc.png', 'PNG')

# Thrasher pentagram: bottom-right (50%, 70%, 100%, 100%)
process(sheet.crop((int(w*0.5), int(h*0.7), w, h))).save('assets/st_pent.png', 'PNG')

print("Stickers processed.")
