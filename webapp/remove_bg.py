import os
os.environ["ORT_PROVIDERS"] = "CPUExecutionProvider"
from rembg import remove

def process_image(input_path, output_path):
    print(f"Processing {input_path}...")
    try:
        with open(input_path, 'rb') as i:
            with open(output_path, 'wb') as o:
                input_data = i.read()
                output_data = remove(input_data)
                o.write(output_data)
        print(f"Saved to {output_path}")
    except Exception as e:
        print(f"Error processing {input_path}: {e}")

process_image('assets/teeth.png', 'assets/teeth_cut.png')
process_image('assets/hand_airpod.jpg', 'assets/hand_airpod_cut.png')
