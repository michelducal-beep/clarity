"""Coarse visual regression at 390 px, tolerant of OS font differences."""
import base64
import json
from pathlib import Path


def compare(page, png, engine, route):
    # Decode in an isolated canvas, never send screenshots off the device.
    tiles = page.evaluate("""async encoded => {
      const bytes = Uint8Array.from(atob(encoded), c => c.charCodeAt(0));
      const image = await createImageBitmap(new Blob([bytes], {type:'image/png'}));
      const {width:w, height:h} = image;
      const canvas = document.createElement('canvas');
      canvas.width = w; canvas.height = h;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(image, 0, 0);
      image.close();
      const data = ctx.getImageData(0,0,w,h).data;
      const sums = Array(50).fill(0), counts = Array(50).fill(0);
      for(let y=0;y<h;y++) for(let x=0;x<w;x++){
        const tile = Math.floor(y*10/h)*5 + Math.floor(x*5/w);
        const i = (y*w+x)*4;
        sums[tile] += (data[i]+data[i+1]+data[i+2])/3;
        counts[tile]++;
      }
      return sums.map((v,i)=>Math.round(v/counts[i]));
    }""", base64.b64encode(png).decode())
    reference = json.loads(Path(__file__).with_name("visual.json").read_text())
    key = f"{engine}-{route}"
    errors = sorted(abs(a-b) for a,b in zip(tiles, reference[key], strict=True))
    mean = sum(errors)/len(errors)
    assert mean < 15 and errors[-3] < 65, (key, mean, errors[-3:])
