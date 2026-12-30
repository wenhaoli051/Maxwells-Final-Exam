"""Shared simulation-study inputs for the compact fibre benchmark."""

from hashlib import sha256

from format import between, require_record, strict_json


SCHEMA='new06-fibre-study-v1'


def sha(path):
    check=sha256()
    with path.open('rb') as src:
        for block in iter(lambda:src.read(2**20),b''):
            check.update(block)
    return check.hexdigest()


def parse_study(path,number_of_phases):
    raw=strict_json(path)
    require_record(raw,('schema','mass_family_index','reduced_k','pwe_center','source_frequency',
                        'frequency_windows_fem','frequency_windows_meep'))
    if raw['schema']!=SCHEMA:
        raise ValueError('Wrong study schema')
    i=raw['mass_family_index']
    if type(i) is not int or not 0<=i<number_of_phases:
        raise ValueError('Select one measured uniform cladding configuration')
    reduced=raw['reduced_k']
    if (not isinstance(reduced,list) or len(reduced)!=2 or not all(between(x,-.5,.5) for x in reduced)
            or max(abs(x) for x in reduced)<.20):
        raise ValueError('Provide its transverse band-edge Bloch coordinate')
    if not between(raw['pwe_center'],1.25,2.15):
        raise ValueError('Provide the estimated normalized parent Dirac frequency')
    if not between(raw['source_frequency'],1.25,2.15):
        raise ValueError('Specify the normalized frequency of the common probe excitation')
    for name in ('frequency_windows_fem','frequency_windows_meep'):
        table=raw[name]
        if not isinstance(table,list) or len(table)!=3:
            raise ValueError(f'Provide three {name} intervals on the submitted beta grid')
        for row in table:
            if (not isinstance(row,list) or len(row)!=2 or not all(between(x,1.25,2.15) for x in row)
                    or not .001<row[1]-row[0]<.012):
                raise ValueError('Each reported interval is narrow, ordered, and measurable on its own grid')
    coarse=sum(raw['frequency_windows_meep'][1])/2
    if abs(coarse-raw['source_frequency'])>.012:
        raise ValueError('The common input excitation must overlap the intended central band')
    return raw
