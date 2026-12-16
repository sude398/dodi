import sys
import requests
import json
sys.stdout.reconfigure(encoding='utf-8')

response = requests.get('https://api.stackexchange.com/2.3/questions?order=desc&sort=activity&site=stackoverflow')
print(response.json()['items'])

for question in response.json()['items']:
    if question['answer_count'] == 0:
        print(question['title'])
        print(question['link'])
    else:
        print("skipped")