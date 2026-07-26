from PIL import Image
import sys

def remove_white_bg(input_path, output_path):
    img = Image.open(input_path).convert("RGBA")
    datas = img.getdata()

    newData = []
    for item in datas:
        # Distance from pure white (255, 255, 255)
        dist = ((255 - item[0])**2 + (255 - item[1])**2 + (255 - item[2])**2)**0.5
        
        if dist < 40:
            # Pure white -> completely transparent
            newData.append((255, 255, 255, 0))
        elif dist < 120:
            # Semi-transparent edge (anti-aliasing)
            alpha = int(((dist - 40) / 80) * 255)
            # Darken the edge slightly to blend better with dark theme
            newData.append((int(item[0]*0.5), int(item[1]*0.5), int(item[2]*0.5), alpha))
        else:
            newData.append(item)

    img.putdata(newData)
    img.save(output_path, "PNG")

remove_white_bg(sys.argv[1], sys.argv[2])
