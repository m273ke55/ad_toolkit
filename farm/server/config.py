import os


def _parse_teams(raw: str):
    teams = {}
    for idx, item in enumerate(raw.split(","), start=1):
        item = item.strip()
        if not item:
            continue
        if "=" in item:
            name, ip = item.split("=", 1)
            teams[name.strip()] = ip.strip()
        else:
            teams[f"Team #{idx}"] = item
    return teams


CONFIG = {
    'TEAMS': _parse_teams(os.environ.get('FARM_TEAMS', 'EnemyTeam=10.60.2.10')),
    'FLAG_FORMAT': os.environ.get('FARM_FLAG_FORMAT', r'[A-Z0-9]{31}='),

    # Default protocol: ructf_http (uses PUT /flags + X-Team-Token, native ForcAD HTTP API)
    # Other built-in protocols: forcad_tcp, ructf_tcp, volgactf
    'SYSTEM_PROTOCOL': os.environ.get('FARM_PROTOCOL', 'ructf_http'),
    'SYSTEM_URL': os.environ.get('FARM_SYSTEM_URL', 'http://10.60.0.10/flags'),
    'SYSTEM_TOKEN': os.environ.get('FARM_TEAM_TOKEN', 'team1-token'),
    'SYSTEM_HOST': os.environ.get('FARM_SYSTEM_HOST', '10.60.0.10'),
    'SYSTEM_PORT': int(os.environ.get('FARM_SYSTEM_PORT', '31337')),
    'TEAM_TOKEN': os.environ.get('FARM_TEAM_TOKEN', 'team1-token'),

    'SUBMIT_FLAG_LIMIT': int(os.environ.get('FARM_SUBMIT_LIMIT', '100')),
    'SUBMIT_PERIOD': int(os.environ.get('FARM_SUBMIT_PERIOD', '5')),
    'FLAG_LIFETIME': int(os.environ.get('FARM_FLAG_LIFETIME', str(5 * 60))),

    'SERVER_PASSWORD': os.environ.get('FARM_PASSWORD', '1234'),
    'ENABLE_API_AUTH': os.environ.get('FARM_ENABLE_API_AUTH', 'false').lower() == 'true',
    'API_TOKEN': os.environ.get('FARM_API_TOKEN', '00000000000000000000'),
}
