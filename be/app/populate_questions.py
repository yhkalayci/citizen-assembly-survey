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
            "short_name": 'Citizens\' Assembly for the Future of Nature',
            "description": 'Now, imagine that a citizens\' assembly is being organised to focus specifically on how the UK protects and renews its natural environment — including farming, food, waterways, marine life, and access to green spaces. Again, you will be asked to choose which person you think would better represent you, as someone who shares a similar background, experiences, and concerns. Please keep in mind that this assembly is focused on the <span style="color: #0f5132">future of nature</span>.'
        }
    ]

    # topics_data = [
    #     {
    #         "short_name": "General Citizens' Assembly",
    #         "description": 'A citizens’ assembly will be formed to suggest solutions to <span className="text-[#7f1425]">various issues</span>. In the following questions, you will be asked to choose which person you think would better represent you and people like you, based only on the information shown about their background, experiences, and situation.'
    #     },
    #     {
    #         "short_name": "Climate Change Policy Citizens' Assembly",
    #         "description": "A second citizens’ assembly will be formed to focus specifically on climate change issues. You will be asked similar questions as before. Please keep in mind that this assembly focuses on climate change."
    #     }
    # ]

    topics = {}
    for t_data in topics_data:
        topic = Topic.objects.create(
            short_name=t_data["short_name"],
            description=t_data["description"]
        )
        topics[topic.short_name] = topic
        print(f"Created topic: {topic.short_name}")

    # Attributes (Demographic Questions)
    attributes_data = [
        {
            "name": "Prolific ID",
            "question": "Please enter your Prolific ID.",
            "options": []
        },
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
            "name": "Ethnicity",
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
            "name": "Education level-Other",
            "question": "What is the highest level of education you have completed?",
            "options": ["No qualifications", "Less than High School", "High School Graduate (including GED)", "Some college or associate degree", "Bachelor's degree", "Postgraduate degree"]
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
            "name": "Nature Engagement Frequency",
            "question": "How often do you engage with nature (parks, outdoors, etc.)?",
            "options": ["Rarely (a few times a year or less)", "Sometimes (about once a month)", "Often (about once a week)", "Very often (several times a week)"],
            "topic": topics.get("Citizens' Assembly for the Future of Nature")
        },
        {
            "name": "Nature Protection Priority",
            "question": "How much should be done overall to protect nature (for example, through actions by individuals, communities, and organisations)?",
            "options": ["Nothing", "A little", "A moderate amount", "A lot"],
            "topic": topics.get("Citizens' Assembly for the Future of Nature")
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
             
        # Create Ranking Question (cancelled)
        # Questions.objects.create(
        #     type='ranking',
        #     topic=topic,
        #     text="Please rank the people below by how well they would represent you, based on similar background,  experiences,  and concerns.",
        #     count=2
        # )
        # print(f"Configured ranking questions (3x) for {topic.short_name}")

    print("Data population complete.")

if __name__ == '__main__':
    populate()
