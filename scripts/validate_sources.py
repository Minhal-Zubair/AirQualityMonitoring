#!/usr/bin/env python3
"""Run explicit provider probes and save only actual HTTP response bodies as fixtures."""
import argparse, json, os, sys, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'data'/'samples'
CITIES={
 'Lahore':(31.5204,74.3587),'Karachi':(24.8607,67.0011),
 'Islamabad':(33.6844,73.0479),'Faisalabad':(31.4504,73.1350),
 'Multan':(30.1575,71.5249),'Peshawar':(34.0151,71.5249),
}

def fetch(url,headers=None):
    req=Request(url,headers={'User-Agent':'AirPulsePakistan-StudentProject/0.1'} | (headers or {}))
    with urlopen(req,timeout=25) as resp:
        raw=resp.read()
        return resp.status,dict(resp.headers),raw

def write_fixture(provider,city,status,headers,raw,url):
    OUT.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    path=OUT/f'{provider}_{city.lower()}_{stamp}.json'
    try: payload=json.loads(raw.decode('utf-8'))
    except Exception: payload={'raw_text':raw.decode('utf-8','replace')}
    wrapper={'provider':provider,'city':city,'retrieved_at_utc':datetime.now(timezone.utc).isoformat(),
             'http_status':status,'request_url_without_secrets':url,'response_headers':{
             k:v for k,v in headers.items() if k.lower() not in ('set-cookie','authorization','x-api-key')},
             'data_type':'MODELLED' if provider=='open-meteo' else 'UNCLASSIFIED_PENDING_STATION_METADATA',
             'response':payload}
    path.write_text(json.dumps(wrapper,indent=2,ensure_ascii=False),encoding='utf-8')
    return path

def probe_open_meteo(city):
    lat,lon=CITIES[city]
    params={'latitude':lat,'longitude':lon,'current':'pm2_5,pm10,nitrogen_dioxide,ozone,carbon_monoxide,sulphur_dioxide,us_aqi','timezone':'UTC'}
    url='https://air-quality-api.open-meteo.com/v1/air-quality?'+urlencode(params)
    status,headers,raw=fetch(url)
    path=write_fixture('open-meteo',city,status,headers,raw,url)
    obj=json.loads(raw.decode('utf-8'))
    current=obj.get('current',{})
    print(f'{city}: HTTP {status} | modelled | measurement/model time={current.get("time","not returned")} | fixture={path.relative_to(ROOT)}')
    return True

def probe_openaq(city):
    key=os.getenv('OPENAQ_API_KEY')
    if not key:
        print(f'{city}: BLOCKED — OPENAQ_API_KEY is not set (key is not requested in chat).')
        return False
    # API v3 location discovery by city name; actual station coverage is not assumed.
    params={'city':city,'limit':100,'page':1}
    url='https://api.openaq.org/v3/locations?'+urlencode(params)
    status,headers,raw=fetch(url,{'X-API-Key':key})
    path=write_fixture('openaq',city,status,headers,raw,url)
    obj=json.loads(raw.decode('utf-8'))
    results=obj.get('results',[])
    print(f'{city}: HTTP {status} | locations returned={len(results)} | inspect station/sensor metadata | fixture={path.relative_to(ROOT)}')
    return True

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--provider',choices=['open-meteo','openaq'],required=True)
    p.add_argument('--cities',nargs='+',choices=sorted(CITIES),default=list(CITIES))
    a=p.parse_args(); successes=0
    for city in a.cities:
        try:
            ok=probe_open_meteo(city) if a.provider=='open-meteo' else probe_openaq(city)
            successes += int(ok)
        except HTTPError as e: print(f'{city}: HTTP ERROR {e.code} — {e.reason}')
        except (URLError,TimeoutError) as e: print(f'{city}: NETWORK ERROR — {e}')
        except Exception as e: print(f'{city}: ERROR — {type(e).__name__}: {e}')
        time.sleep(0.25)
    print(f'Probe finished: {successes}/{len(a.cities)} successful. Review fixtures; success does not by itself prove station coverage or freshness cadence.')
    return 0 if successes else 2
if __name__=='__main__': sys.exit(main())
