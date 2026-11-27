import struct
import os
import glob

def get_stl_dimensions(filepath):
    try:
        with open(filepath, 'rb') as f:
            # Skip header
            f.read(80)
            # Read triangle count
            count_data = f.read(4)
            if len(count_data) < 4:
                return None
            count = struct.unpack('<I', count_data)[0]
            
            min_x = float('inf')
            max_x = float('-inf')
            min_y = float('inf')
            max_y = float('-inf')
            min_z = float('inf')
            max_z = float('-inf')
            
            # Each triangle is 50 bytes: 12 bytes normal (ignored), 36 bytes for 3 vertices (3x4x3), 2 bytes attribute
            # We can read in chunks for speed, but let's keep it simple and safe first.
            # 50 bytes * count might be large, so we read iteratively.
            
            # Optimization: Read all data at once if file is not huge (1.5MB is small)
            # 1.5MB is tiny, so we can read all.
            
            data = f.read()
            
            # Expected size check
            if len(data) < count * 50:
                print(f"Warning: File {filepath} appears truncated.")
                return None

            offset = 0
            for _ in range(count):
                # Skip normal (12 bytes)
                offset += 12
                
                # Read 3 vertices (3 floats each -> 12 bytes * 3 = 36 bytes)
                for _ in range(3):
                    gx, gy, gz = struct.unpack_from('<fff', data, offset)
                    min_x = min(min_x, gx)
                    max_x = max(max_x, gx)
                    min_y = min(min_y, gy)
                    max_y = max(max_y, gy)
                    min_z = min(min_z, gz)
                    max_z = max(max_z, gz)
                    offset += 12
                
                # Skip attribute byte count (2 bytes)
                offset += 2
                
            width = max_x - min_x
            depth = max_y - min_y
            height = max_z - min_z
            
            return (width, depth, height)

    except Exception as e:
        print(f"Error reading {filepath}: {e}")
        return None

def main():
    directory = "./model_files/v2.2.0"
    files = sorted(glob.glob(os.path.join(directory, "*.stl")))
    
    print(f"{'Filename':<30} | {'Width (X)':<10} | {'Depth (Y)':<10} | {'Height (Z)':<10}")
    print("-" * 70)
    
    results = []
    
    for filepath in files:
        dims = get_stl_dimensions(filepath)
        filename = os.path.basename(filepath)
        if dims:
            w, d, h = dims
            # Filter for the specific files we saw earlier or just print all?
            # User asked "die slt datei auslesen" (singular), but there are many.
            # I will print all but sort by volume or just name.
            # Let's print all for now.
            print(f"{filename:<30} | {w:8.2f}mm | {d:8.2f}mm | {h:8.2f}mm")
            results.append((filename, w, d, h))
        else:
             print(f"{filename:<30} | {'Error':<10} | {'Error':<10} | {'Error':<10}")

if __name__ == "__main__":
    main()
