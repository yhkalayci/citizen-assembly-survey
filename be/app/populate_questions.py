import os
import django
import sys

# Add the project directory to the sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "app.settings")
django.setup()

from survey.models import Topic, Attributes, Questions

def populate():
    print("Clearing existing data...")
    Questions.objects.all().delete()
    Attributes.objects.all().delete()
    Topic.objects.all().delete()
    print("Data cleared.")

    print("Populating data...")

    # Topics

    topics_data = [
        {
            "short_name": 'Citizens\' Assembly on Climate Change',
            "tab_name": 'Climate Change',
            "description": 'Imagine that a citizens\' assembly is being organised to focus specifically on <span style="color: #7f1425">climate change issues</span>. You will be asked to choose which person you think would better represent you, as someone who shares a similar background, experiences, and concerns. Please keep in mind that this assembly is focused on <span style="color: #7f1425">climate change</span>.'
        }
    ]

    topics = {}
    for t_data in topics_data:
        topic = Topic.objects.create(
            short_name=t_data["short_name"],
            tab_name=t_data["tab_name"],
            description=t_data["description"]
        )
        topics[topic.short_name] = topic
        print(f"Created topic: {topic.short_name}")

    # Attributes (Demographic Questions)
    attributes_data = [
        {
            "name": "Age group",
            "question": "What is your age group?",
            "options": ["16-29", "30-44", "45-60", "60+"]
        },
        {
            "name": "Gender",
            "question": "What is your gender?",
            "options": ["Male", "Female", "Other"]
        },
        {
            "name": "Disability status",
            "question": "Do you have a long-term health condition or disability?",
            "options": ["Yes", "No", "Prefer not to say"]
        },
        {
            "name": "Ethnicity-UK",
            "question": "Which of the following best describes your ethnic background?",
            "options": ["Asian", "Black", "Mixed or Multiple Race", "White", "Other"]
        },
        {
            "name": "Region of residence-UK",
            "question": "Where do you live?",
            "options": ["London", "South East", "South West", "West Midlands", "East Midlands", "East of England", "Yorkshire and the Humber","North West", "North East", "Wales", "Scotland", "Northern Ireland"]

        },
        {
            "name": "Area type",
            "question": "Which of the following best describes the area you live in?",
            "options": ["Urban - city or dense metropolitan area", "Suburban - town or residential area near a city", "Rural -  village, countryside, or sparsely populated area"]
        },
        {
            "name": "Education level-UK",
            "question": "What is the highest level of education you have completed?",
            "options": ["No qualifications", "GCSEs or equivalent", "A-levels or equivalent", "Apprenticeship qualification", "Bachelor's degree", "Postgraduate degree"]

        },
        {
            "name": "Political alignment-UK",
            "question": "Generally speaking, which of the following political parties do you feel most closely aligns with your views?",
            "options":["Conservative", "Green", "Labour", "Liberal Democrat", "Plaid Cymru", "Reform", "Scottish National Party", "Other/ None of the above"]
        },
        {
            "name": "Climate Concern Level",
            "question": "How concerned, if at all, are you about climate change, sometimes referred to as ‘global warming’?",
            "options": ["Very Concerned", "Fairly Concerned", "Not Very Concerned", "Not at all"]
        }
    ]

    for a_data in attributes_data:
        attr = Attributes.objects.create(
            name=a_data["name"],
            question=a_data["question"],
            options=a_data["options"],
            topic=a_data.get("topic")
        )
        print(f"Created attribute: {attr.name}")

    for topic_name, topic in topics.items():
        # Create Attribute Selection Question (1 time)
        # Questions.objects.create(
        #     type='attribute_selection',
        #     topic=topic,
        #     text="Select the top 5 most important demographic attributes",
        #     options=attr_selection_options,
        #     count=1
        # )
        # print(f"Configured attribute selection for {topic.short_name}")
        
        # Create Pairwise Question (10 times)
        Questions.objects.create(
            type='pairwise',
            topic=topic,
            text="Which person do you feel would better represent you, as someone who shares a similar background,  experiences,  and concerns?",
            count=10
        )
        print(f"Configured pairwise questions (10x) for {topic.short_name}")
             
        # Create Rating Question (5 times)
        # Questions.objects.create(
        #     type='rating',
        #     topic=topic,
        #     text="How closely do you think this individual would represent you?",
        #     count=5
        # )
        # print(f"Configured rating questions (5x) for {topic.short_name}")
             
        # Ranking questions are intentionally disabled for this version.

    print("Data population complete.")

if __name__ == '__main__':
    populate()
