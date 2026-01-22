import os
import django
import sys

# Add the project directory to the sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "app.settings")
django.setup()

from survey.models import Topic

def update_topics():
    print("Updating topic descriptions...")
    
    updates = [
        {
            "short_name": "General Citizens' Assembly",
            "description": 'A citizens’ assembly will be formed to suggest solutions to <span style="color: #7f1425">various issues</span>. In the following questions, you will be asked to choose which person you think would better represent you and people like you, based only on the information shown about their background, experiences, and situation.'
        },
        {
            "short_name": "Climate Change Policy Citizens' Assembly",
            "description": 'A second citizens’ assembly will be formed to focus specifically on <span style="color: #7f1425">climate change issues</span>. You will be asked similar questions as before. Please keep in mind that this assembly focuses on climate change.'
        }
    ]
    
    for update in updates:
        try:
            topic = Topic.objects.get(short_name=update["short_name"])
            topic.description = update["description"]
            topic.save()
            print(f"Updated description for: {update['short_name']}")
        except Topic.DoesNotExist:
            print(f"Topic not found: {update['short_name']}")
            
    print("Update complete.")

if __name__ == '__main__':
    update_topics()
