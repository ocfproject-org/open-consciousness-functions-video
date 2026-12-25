"""Optional style compatibility, capability and genuine native deterministic frames."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import yaml

from ocf_video.compiler import ValidationError, compile_session
from ocf_video import render
from ocf_video.providers.ffmpeg import MediaError

ROOT=Path(__file__).resolve().parents[1]
PILOT=ROOT/'sessions/forest-meadow-pilot.yaml'
LOCALE=ROOT/'sessions/locales/en-US.yaml'
PROOF=ROOT/'sessions/cinematic-scenery-proof.yaml'
PROOF_LOCALE=ROOT/'sessions/locales/cinematic-proof-en-US.yaml'


class CinematicTests(unittest.TestCase):
    def test_explicit_style_and_unchanged_default(self):
        baseline=compile_session(PILOT,LOCALE)
        self.assertNotIn('style',baseline['render'])
        self.assertEqual(baseline['clock'],{'frame_count':5400,'sample_count':8640000,'sample_rate':48000})
        self.assertEqual(render.validate_render_style(baseline),'m1-simple-v1')
        proof=compile_session(PROOF,PROOF_LOCALE)
        self.assertEqual(proof['render']['style'],'cinematic-matte-v1')
        self.assertEqual(proof['clock'],{'frame_count':288,'sample_count':576000,'sample_rate':48000})
        with patch.object(render,'cinematic_support',return_value={'ready':False}):
            with self.assertRaisesRegex(MediaError,'no automatic install or downgrade'):
                render.validate_render_style(proof)
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'bad.yaml';source=yaml.safe_load(PROOF.read_text())
            source['render']['width']=640;source['render']['height']=360
            file.write_text(yaml.safe_dump(source))
            with self.assertRaisesRegex(ValidationError,'native 1280x720 or 1920x1080'):
                compile_session(file,PROOF_LOCALE)
            source['render']['style']='external-script';file.write_text(yaml.safe_dump(source))
            with self.assertRaises(ValidationError): compile_session(file,PROOF_LOCALE)

    @unittest.skipUnless(render.cinematic_support()['ready'],'optional pinned CPU cinematic packages unavailable; baseline remains supported')
    def test_native_detail_seek_parallax_and_still_return(self):
        from ocf_video.cinematic import scenic_matte
        from PIL import Image
        proof=compile_session(PROOF,PROOF_LOCALE)
        proof['render']['width'],proof['render']['height']=1280,720
        one=render.SceneRenderer(proof)
        # Source frames span actual moving forest, exact in-range fade,
        # meadow motion, and static return. Render absolute seeks in two orders.
        indices=(24,120,143,144,162,180,239,240,270,287)
        first={i:hashlib.sha256(one.frame(i)).digest() for i in indices}
        second=render.SceneRenderer(proof)
        self.assertEqual(first,{i:hashlib.sha256(second.frame(i)).digest() for i in reversed(indices)})
        self.assertEqual(first[143],first[144]);self.assertEqual(first[239],first[240])
        self.assertNotEqual(first[24],first[120]);self.assertNotEqual(first[144],first[162])
        self.assertEqual(first[270],first[287])
        self.assertEqual(len(one.frame(120)),1280*720*3)
        # Actual native texture: neighboring pixels naturally vary throughout
        # the image, not an integer nearest-neighbor enlargement of flat art.
        img=Image.frombytes('RGB',(1280,720),one.frame(120));crop=img.crop((100,150,700,450))
        self.assertGreater(len(crop.getcolors(180000) or []),1000)
        # At a fixed exact timestamp, reducing motion changes the camera state
        # without changing its clock or asset; a static return is still.
        reduced=dict(proof,accessibility=dict(proof['accessibility'],reduced_motion=True))
        slow=render.SceneRenderer(reduced)
        self.assertNotEqual(hashlib.sha256(slow.frame(120)).digest(),first[120])
        self.assertEqual(hashlib.sha256(slow.frame(287)).digest(),first[287])
        self.assertEqual(scenic_matte.cache_info().currsize,2)

    @unittest.skipUnless(render.cinematic_support()['ready'], 'optional pinned CPU cinematic packages unavailable; baseline remains supported')
    def test_actual_native_1080p_meadow_frame(self):
        from PIL import Image
        proof = compile_session(PROOF, PROOF_LOCALE)
        self.assertEqual((proof['render']['width'], proof['render']['height']), (1920, 1080))
        renderer = render.SceneRenderer(proof)
        # Frame 204 is a fully settled meadow after the authored crossfade.
        # This exercises the native 1080p renderer, not an enlarged 720p image.
        frame = renderer.frame(204)
        self.assertEqual(len(frame), 1920 * 1080 * 3)
        image = Image.frombytes('RGB', (1920, 1080), frame)
        crop = image.crop((300, 650, 1000, 1000))
        self.assertGreater(len(crop.getcolors(700 * 350) or []), 1000)
        self.assertEqual(hashlib.sha256(frame).digest(), hashlib.sha256(renderer.frame(204)).digest())


if __name__ == '__main__': unittest.main()
