from collections import ChainMap
import pathlib
import re
import mimetypes
import copy

from pydictionaria import sfm2cldf
from pydictionaria.sfm_lib import Database as SFM, Entry
from pydictionaria.dataset import Dataset as BaseDataset

MEDIA = '21628368'


def iter_media(media, catalog, checksums):
    checksums = {(r['objid'], r['fname']): r['md5'] for r in checksums}

    for m in media:
        m = dict(m)
        comps = m['Download_URL'].unsplit().split('/')
        objid, fname = comps[-2:]
        fname = pathlib.Path(fname)
        ext = mimetypes.guess_extension(m['Media_Type'])
        assert ext in {'.jpg', '.tiff'}
        m.update(
            ID=checksums[objid, fname.name],
            Name=f"{checksums[objid, fname.name]}{ext}",
            Download_URL=f'https://zenodo.org/records/{MEDIA}/files/media_{objid[6]}.zip',
            Path_In_Zip=f'media/{objid[:7]}/{objid}/{fname.name}',
        )
        yield m
        for derived in ['web.jpg', 'thumbnail.jpg']:
            d = copy.copy(m)
            d.update(
                ID=checksums[objid, derived],
                Name=f"{checksums[objid, derived]}.jpg",
                Path_In_Zip=f'media/{objid[:7]}/{objid}/{derived}')
            yield d


LX_PATTERN = re.compile('(?P<lx>[^0-9]+)(?P<hm>[0-9]+)$')
SEP = re.compile(',|;')


def preprocess(entry):
    new = Entry()
    for i, (marker, content) in enumerate(entry):
        if marker == 'cf':
            lxs = []
            for s in SEP.split(content):
                s = s.strip()
                if s:
                    m = LX_PATTERN.match(s)
                    if m:
                        s = '{0} {1}'.format(m.group('lx').strip(), m.group('hm'))
                    lxs.append(s)
            content = ' ; '.join(lxs)
        new.append((marker, content))

    return new


class Dataset(BaseDataset):
    dir = pathlib.Path(__file__).parent
    id = "teop"

    def cmd_makecldf(self, args):
        with self.cldf_log() as cldf_log:
            tables = self.process_sfm(self.get_sfm(preprocessor=preprocess), cldf_log)
            tables.media = list(self.media_catalog.iter_media_rows(self.md.language.id))
            self.media_catalog.add_derived_media_references(tables.senses)

            self.make_schema(args.writer.cldf, tables)

            tables.ensure_required_columns(args.writer.cldf, cldf_log)
            tables.remove_senseless_entries(cldf_log)

        self.add_properties(args.writer.cldf)
        args.writer.objects['LanguageTable'] = [self.md.language_row()]
        tables.write(args.writer)
