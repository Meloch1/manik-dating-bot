from PIL import Image
import sys

# Open the image
img = Image.open(sys.argv[1])

# Calculate new size (e.g. 8 times smaller)
pixel_size = 6
small_size = (img.width // pixel_size, img.height // pixel_size)

# Resize down using bilinear interpolation
small_img = img.resize(small_size, resample=Image.Resampling.BILINEAR)

# Resize back to original size using nearest neighbor to create chunky pixels
pixelated_img = small_img.resize(img.size, resample=Image.Resampling.NEAREST)

# Save
pixelated_img.save(sys.argv[2], "PNG")
