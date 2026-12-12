import sys, os, subprocess
out=sys.argv[1]; clips=sys.argv[2:]
tiles=[]
os.makedirs(os.path.dirname(out),exist_ok=True)
for i,src in enumerate(clips):
    d=float(subprocess.run(["ffprobe","-v","error","-show_entries","format=duration","-of","csv=p=0",src],capture_output=True,text=True).stdout.strip() or 1)
    for j in range(2):
        t=max(0.2,d*(0.25+0.4*j)); p=out.replace(".jpg",f"_{i}_{j}.jpg")
        subprocess.run(["ffmpeg","-y","-v","error","-ss",f"{t:.2f}","-i",src,"-frames:v","1",
                        "-vf","scale=240:427:force_original_aspect_ratio=increase,crop=240:427",p],capture_output=True)
        if os.path.exists(p): tiles.append(p)
cols=len(clips)
args=["ffmpeg","-y","-v","error"]
for t in tiles: args+=["-i",t]
filt="".join(f"[{k}:v]" for k in range(len(tiles)))+f"xstack=inputs={len(tiles)}:layout="+"|".join(f"{(k%cols)*240}_{(k//cols)*427}" for k in range(len(tiles)))+":fill=black"
args+=["-filter_complex",filt,out]
subprocess.run(args,capture_output=True)
print(out,len(tiles))
