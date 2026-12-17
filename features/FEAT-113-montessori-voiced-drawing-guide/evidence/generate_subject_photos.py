import sys, time, urllib.parse, urllib.request, io, os, json
from PIL import Image
WIDE = ", product photo of a small toy model standing on a light wooden table, the whole toy is centered and small in the frame with lots of empty space around it, all wheels or parts visible, nothing cut off"
STYLE = "soft natural lighting, friendly and gentle, children's picture-book realistic photo style, full subject visible and centered, plain simple light background, no text, no watermark"
S = {
 "rabbit":"a cute white rabbit sitting upright facing the camera, full body with ears and feet",
 "cat":"a friendly orange tabby cat sitting upright facing the camera, full body with tail",
 "dog":"a friendly golden retriever puppy sitting facing the camera, full body with tail",
 "duck":"a cute yellow duckling standing side view, full body with beak and feet",
 "chicken":"a friendly hen standing side view, full body with comb, beak, wings, tail and feet",
 "fish":"a colorful goldfish swimming side view, full body with fins and tail",
 "elephant":"a cute baby elephant standing in a bright sunny green meadow, side view, full body with trunk, big ears, small tusks, four legs and tail, whole animal visible with space around it, cheerful bright colours",
 "car":"a cute red toy family car"+WIDE,
 "bus":"a cute yellow toy city bus"+WIDE,
 "truck":"a cute blue toy cargo truck"+WIDE,
 "train":"a cute red toy steam train with a few carriages"+WIDE,
 "boat":"a cute wooden toy sailing boat"+WIDE,
 "airplane":"a cute white toy passenger airplane"+WIDE,
 "bicycle":"a cute toy bicycle"+WIDE,
 "astronaut":"a friendly astronaut in a white spacesuit standing facing the camera, helmet, arms, legs and boots visible",
 "doctor":"a friendly smiling doctor in a white coat with a stethoscope, standing facing the camera, full body",
 "teacher":"a friendly smiling female teacher holding a book, standing facing the camera, full body",
 "chef":"a friendly smiling chef in a white chef hat and apron, standing facing the camera, full body",
 "firefighter":"a friendly smiling firefighter in a red helmet and uniform, standing facing the camera, full body",
 "police":"a friendly smiling police officer in uniform and cap, standing facing the camera, full body",
 "farmer":"a friendly smiling farmer in a conical straw hat standing facing the camera, full body",
}
only = sys.argv[1:] or list(S)
for sid in only:
    out=f"{sid}.jpg"
    if os.path.exists(out): continue
    prompt=f"{S[sid]}, {STYLE}"
    for attempt in range(40):
        url="https://image.pollinations.ai/prompt/"+urllib.parse.quote(prompt)+f"?width=1024&height=1024&nologo=true&seed={attempt+11}"
        try:
            data=urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=120).read()
            im=Image.open(io.BytesIO(data)).convert("RGB")
            w,h=im.size
            side=int(min(w,h)*0.925)  # drops the service's corner mark at the bottom
            left=(w-side)//2
            im.crop((left,0,left+side,side)).save(out,quality=92)
            print(sid,"ok",im.size,flush=True); break
        except Exception as e:
            print(sid,"retry",attempt,str(e)[:60],flush=True); time.sleep(40)
