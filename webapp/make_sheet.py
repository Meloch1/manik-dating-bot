from PIL import Image
import sys

def process_stickers(input_path, output_path):
    img = Image.open(input_path).convert("RGBA")
    datas = img.getdata()
    
    # Sample top-left pixel as background color
    bg_color = datas[0]
    
    newData = []
    for item in datas:
        # Distance from background color
        dist = ((item[0]-bg_color[0])**2 + (item[1]-bg_color[1])**2 + (item[2]-bg_color[2])**2)**0.5
        
        if dist < 30:
            # Transparent
            newData.append((255, 255, 255, 0))
        elif dist < 50:
            # Semi-transparent for anti-aliasing
            alpha = int(((dist - 30) / 20) * 255)
            newData.append((item[0], item[1], item[2], alpha))
        else:
            newData.append(item)

    img.putdata(newData)
    img.save(output_path, "PNG")

process_stickers(sys.argv[1], sys.argv[2])
