#!/usr/bin/env python3
"""Scope an existing Wahapedia 11e CSV export to one or more faction IDs.
Uses only the Python standard library. The default output contains factual
fields, identifiers and references, not source prose. --preserve-local-text
is for processing local CSVs that the operator is entitled to use.
"""
import argparse
import json
import re
from collections import Counter
from html import unescape
from pathlib import Path

FILES = '''Factions Source Datasheets Datasheets_abilities Datasheets_keywords
Datasheets_models Datasheets_options Datasheets_wargear Datasheets_unit_composition
Datasheets_models_cost Datasheets_stratagems Datasheets_enhancements
Datasheets_detachment_abilities Datasheets_leader Stratagems Abilities Enhancements
Enhancements_wargear Detachment_abilities Detachments Detachments_chapter_dp Last_update'''.split()
UNIT_TABLES = [x for x in FILES if x.startswith('Datasheets_') and x != 'Datasheets_leader']
DEFINITIONS = {'Datasheets_abilities': ('Abilities', 'ability_id'),
               'Datasheets_stratagems': ('Stratagems', 'stratagem_id'),
               'Datasheets_enhancements': ('Enhancements', 'enhancement_id'),
               'Datasheets_detachment_abilities': ('Detachment_abilities', 'detachment_ability_id')}
PROSE = {'legend', 'description', 'loadout', 'transport', 'leader_head', 'leader_footer',
         'damaged_description', 'inv_sv_descr', 'base_size_descr'}


def clean(s):
    return ' '.join(unescape(re.sub(r'<[^>]*>', ' ', s)).split())


def read_tables(folder):
    result = {}
    for name in FILES:
        f = folder / (name + '.csv')
        if not f.is_file():
            raise FileNotFoundError(f'Missing expected export table: {f}')
        with f.open(encoding='utf-8-sig', newline='') as h:
            # This export uses literal pipes and trailing separators. Some
            # descriptions contain unquoted physical line breaks. Reassemble
            # records before splitting, rather than silently dropping them.
            header = h.readline().rstrip('\r\n').split('|')
            if not header or header[-1] != '':
                raise ValueError(f'Unexpected CSV header: {f}')
            expected = len(header) - 1
            rows, pending = [], ''
            for i, line in enumerate(h, 2):
                pending += line
                if pending.rstrip('\r\n').endswith('|') and pending.count('|') >= expected:
                    values = pending.rstrip('\r\n').split('|')
                    if len(values) != len(header):
                        raise ValueError(f'Malformed CSV record ending on line {i}: {f}')
                    rows.append(dict(zip(header[:-1], values[:-1])))
                    pending = ''
            if pending.strip():
                raise ValueError(f'Unterminated CSV record: {f}')
            result[name] = rows
    return result


def ids(rows, key='id'):
    return {r.get(key) for r in rows if r.get(key)}


def project(tables, chosen):
    units = [r for r in tables['Datasheets'] if r['faction_id'] in chosen]
    u = ids(units)
    if not u:
        raise ValueError(f'No datasheets for faction IDs {sorted(chosen)}')
    out = {'Datasheets': units}
    for name in UNIT_TABLES:
        out[name] = [r for r in tables[name] if r['datasheet_id'] in u]
    out['Datasheets_leader'] = [r for r in tables['Datasheets_leader']
                               if r['leader_id'] in u or r['attached_id'] in u]
    for link_table, (definition, link_key) in DEFINITIONS.items():
        references = ids(out[link_table], link_key)
        out[definition] = [r for r in tables[definition]
                           if r['id'] in references or r.get('faction_id') in chosen]
    detachment_ids = set().union(*(ids(out[name], 'detachment_id') for name in
                                  ('Stratagems', 'Enhancements', 'Detachment_abilities')))
    out['Detachments'] = [r for r in tables['Detachments']
                          if r['id'] in detachment_ids or r['faction_id'] in chosen]
    out['Detachments_chapter_dp'] = [r for r in tables['Detachments_chapter_dp']
                                    if r['detachment_id'] in ids(out['Detachments'])]
    out['Enhancements_wargear'] = [r for r in tables['Enhancements_wargear']
                                   if r['enhancement_id'] in ids(out['Enhancements'])]
    out['Source'] = [r for r in tables['Source'] if r['id'] in ids(units, 'source_id')]
    faction_ids = chosen | set().union(*(ids(out[name], 'faction_id') for name in
                    ('Abilities', 'Stratagems', 'Enhancements', 'Detachment_abilities', 'Detachments')))
    out['Factions'] = [r for r in tables['Factions'] if r['id'] in faction_ids]
    out['Last_update'] = tables['Last_update']
    external_ids = ids(out['Datasheets_leader'], 'leader_id') | ids(out['Datasheets_leader'], 'attached_id')
    external_units = [{k:v for k,v in r.items() if k in ('id','name','faction_id','source_id','link')}
                      for r in tables['Datasheets'] if r['id'] in external_ids - u]
    return out, external_units


def default_loadout(s):
    result = []
    for m in re.finditer(r'<b>(.*?)</b>\s*(.*?)(?=<br\s*/?>\s*<br\s*/?>\s*<b>|$)', s, re.I | re.S):
        head, val = clean(m.group(1)), clean(m.group(2))
        if ' is equipped with:' in head:
            subject = head.split(' is equipped with:', 1)[0]
        else:
            continue
        result.append({'model_scope': subject, 'items': [x.strip().rstrip('.') for x in val.split(';') if x.strip()]})
    return result


def factual_row(name, row):
    result = {k:v for k,v in row.items() if k not in PROSE}
    omitted = [k for k in row if k in PROSE and row[k]]
    if name in ('Datasheets_wargear','Enhancements_wargear'):
        result['weapon_ability_tags'] = [clean(x) for x in row.get('description','').split(',') if clean(x)]
        omitted = [x for x in omitted if x != 'description']
    if name == 'Datasheets_models_cost':
        result['cost_label'] = clean(row.get('description',''))
        omitted = [x for x in omitted if x != 'description']
    if name == 'Datasheets_unit_composition':
        s = clean(row.get('description',''))
        match = re.match(r'^(\d+)(?:\s*[-–]\s*(\d+))?\s+(.*)$', s)
        if match:
            result['min_models'] = int(match.group(1))
            result['max_models'] = int(match.group(2) or match.group(1))
            result['model_label'] = match.group(3)
            omitted = [x for x in omitted if x != 'description']
    if name == 'Datasheets':
        result['default_loadout'] = default_loadout(row.get('loadout',''))
        cap = re.search(r'transport capacity of (\d+)', clean(row.get('transport','')), re.I)
        if cap: result['transport_capacity'] = int(cap.group(1))
    if omitted:
        result['source_text_fields'] = omitted
    return result


def audit(out, external):
    issues = []
    for link, (definition, key) in DEFINITIONS.items():
        missing = ids(out[link], key) - ids(out[definition])
        if missing: issues.append({'relation':link+' -> '+definition, 'missing_ids':sorted(missing)})
    for name, field, target in [('Datasheets','source_id','Source'),
                               ('Stratagems','detachment_id','Detachments'),
                               ('Enhancements','detachment_id','Detachments'),
                               ('Detachment_abilities','detachment_id','Detachments'),
                               ('Enhancements_wargear','enhancement_id','Enhancements')]:
        missing = ids(out[name],field) - ids(out[target])
        if missing: issues.append({'relation':name+' -> '+target,'missing_ids':sorted(missing)})
    for field in ('leader_id','attached_id'):
        missing = ids(out['Datasheets_leader'],field) - (ids(out['Datasheets']) | ids(external))
        if missing: issues.append({'relation':'Datasheets_leader.'+field,'missing_ids':sorted(missing)})
    for name in ('Factions','Source','Datasheets','Abilities','Stratagems','Enhancements','Detachments','Detachment_abilities'):
        dup = [k for k,c in Counter(row['id'] for row in out[name]).items() if c>1]
        if dup: issues.append({'table':name,'duplicate_ids':dup})
    return issues


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('csv_directory',type=Path)
    cli.add_argument('--faction',nargs='+',default=['AS'],help='Wahapedia faction ID (e.g. AS)')
    cli.add_argument('--output',type=Path,default=Path('faction_facts.json'))
    cli.add_argument('--preserve-local-text',action='store_true',help='Keep every field from your local export; local use only if permitted')
    args = cli.parse_args()
    t = read_tables(args.csv_directory)
    out, ext = project(t, set(args.faction))
    issues = audit(out, ext)
    report = {'source': 'Wahapedia 11th edition CSV export (community, not official GW)',
              'source_url': 'https://wahapedia.ru/wh40k11ed/the-rules/data-export/',
              'selected_factions': args.faction, 'source_updated': t['Last_update'],
              'mode': 'local-source-fields' if args.preserve_local_text else 'factual-fields-and-rule-references',
              'counts': {k: len(v) for k,v in out.items()}, 'referential_issues': issues,
              'external_leader_datasheet_references': ext,
              'tables': {k: v if args.preserve_local_text else [factual_row(k,r) for r in v] for k,v in out.items()}}
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='tables'},ensure_ascii=False,indent=2))
    if issues: print('WARNING: check referential issues before importing into any army builder.')

if __name__ == '__main__':
    main()
