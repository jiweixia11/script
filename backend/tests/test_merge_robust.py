
import os
import subprocess
import shutil

def test_merge():
    # Setup paths
    base_dir = os.path.dirname(os.path.abspath(__file__))
    output_dir = os.path.join(base_dir, "test_output")
    if os.path.exists(output_dir):
        shutil.rmtree(output_dir)
    os.makedirs(output_dir)
    
    # Find ffmpeg
    ffmpeg_path = os.path.abspath(os.path.join(base_dir, "../bin/ffmpeg"))
    if not os.path.exists(ffmpeg_path):
        print(f"FFmpeg not found at {ffmpeg_path}")
        return

    print(f"Using FFmpeg: {ffmpeg_path}")

    # 1. Generate Dummy Inputs (Sine waves)
    part1 = os.path.join(output_dir, "part1.wav")
    part2 = os.path.join(output_dir, "part2.wav")
    
    # Part 1: 3 seconds, 440Hz
    subprocess.run([
        ffmpeg_path, "-f", "lavfi", "-i", "sine=f=440:d=3", 
        "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", "-y", part1
    ], check=True, stderr=subprocess.DEVNULL)
    
    # Part 2: 3 seconds, 880Hz
    subprocess.run([
        ffmpeg_path, "-f", "lavfi", "-i", "sine=f=880:d=3", 
        "-ar", "44100", "-ac", "2", "-c:a", "pcm_s16le", "-y", part2
    ], check=True, stderr=subprocess.DEVNULL)
    
    # 2. Generate Silence
    silence = os.path.join(output_dir, "silence.wav")
    subprocess.run([
        ffmpeg_path, "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo:d=0.5", 
        "-c:a", "pcm_s16le", "-y", silence
    ], check=True, stderr=subprocess.DEVNULL)
    
    # 3. Create Concat List
    concat_list_path = os.path.join(output_dir, "concat.txt")
    with open(concat_list_path, "w") as f:
        f.write(f"file '{part1}'\n")
        f.write(f"file '{silence}'\n")
        f.write(f"file '{part2}'\n")
        
    # 4. Merge
    out_mp3 = os.path.join(output_dir, "merged.mp3")
    cmd = [
        ffmpeg_path, "-y", "-f", "concat", "-safe", "0",
        "-i", concat_list_path,
        "-c:a", "libmp3lame", "-b:a", "128k", 
        "-ar", "44100", "-ac", "2", 
        "-id3v2_version", "3",
        out_mp3
    ]
    
    print("Running merge command...")
    res = subprocess.run(cmd, capture_output=True, text=True)
    
    if res.returncode != 0:
        print("Merge Failed!")
        print(res.stderr)
    else:
        print("Merge Success!")
        # Check duration
        cmd_dur = [
            ffmpeg_path, "-i", out_mp3, "-f", "null", "-"
        ]
        res_dur = subprocess.run(cmd_dur, capture_output=True, text=True)
        print(res_dur.stderr)

if __name__ == "__main__":
    test_merge()
