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
            "short_name": "General Citizens' Assembly",
            "description": "Imagine a citizens’ assembly formed to deliberate to address <b>various local and regional issues</b>. The goal is to ensure that people who do not directly participate are nevertheless represented by someone with a similar background and lived experiences.</br>\n\n In the following questions, you will be asked to choose which person would better represent you and people like you, based on the information provided about each person’s background, experiences, and situation. Please base your choice only on the attributes shown. There is no right or wrong answer - we are interested in your personal judgment."
        },
        {
            "short_name": "Climate Change Policy Citizens' Assembly",
            "description": "Now imagine a citizens’ assembly formed to address <b>climate change policies</b> in your region. The goal is to ensure that people who do not directly participate are nevertheless represented by someone with a similar background and lived experiences.</br>\n\n In the following questions, you will be asked to choose which person would better represent you and people like you, based on the information provided about each person’s background, experiences, and situation. Please base your choice only on the attributes shown. There is no right or wrong answer - we are interested in your personal judgment."
        }
    ]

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
            "name": "Age Group",
            "question": "What is your age group?",
            "options": ["16-29", "30-44", "45-60", "60+"]
        },
        {
            "name": "Gender",
            "question": "What is your gender?",
            "options": ["Male", "Female", "Other"]
        },
        {
            "name": "Disability",
            "question": "Do you have a long-term health condition or disability?",
            "options": ["Yes", "No", "Prefer not to say"]
        },
        {
            "name": "Country of Residence",
            "question": "In which country do you permanently live?",
            "options": ["UK", "Australia", "Other"]
        },
        {
            "name": "Ethnicity-UK",
            "question": "Which of the following best describes your ethnic background?",
            "options": ["Asian", "Black", "Mixed or Multiple Race", "White", "Other"]
        },
        {
            "name": "Ethnicity-Australia",
            "question": "Which of the following best describes your ethnic background?",
            "options": ["Asian", "Black", "Indigenous Australian", "Mixed or Multiple Race", "White", "Other"]
        },
        {
            "name": "Ethnicity-Other",
            "question": "Which of the following best describes your ethnic background?",
            "options": ["Asian", "Black", "Mixed or Multiple Race", "White", "Other"]
        },
        {
            "name": "Residence-Other",
            "question": "What type of area do you live in?",
            "options": ["Urban (Large city)", "Suburban", "Small town", "Rural", "Remote rural"]
        },
        {
            "name": "Residence-UK",
            "question": "Where do you live?",
            "options": ["London", "South East", "South West", "West Midlands", "East Midlands", "East of England", "Yorkshire and the Humber","North West", "North East", "Wales", "Scotland", "Northern Ireland"]

        },
        {
            "name": "Residence-Australia",
            "question": "Where do you live?",
            "options": ["ACT","New South Wales", "Northern Territory", "Queensland", "South Australia", "Tasmania", "Victoria", "Western Australia"]
        },
        {
            "name": "Area of Living",
            "question": "Which of the following best describes the area you live in?",
            "options": ["Urban - city or dense metropolitan area", "Suburban - town or residential area near a city", "Rural -  village, countryside, or sparsely populated area"]
        },
        {
            "name": "Education-Other",
            "question": "What is the highest level of education you have completed?",
            "options": ["No qualifications", "Less than High School", "High School Graduate (including GED)", "Some college or associate degree", "Bachelor's degree", "Postgraduate degree"]
        },
        {
            "name": "Education-UK",
            "question": "What is the highest level of education you have completed?",
            "options": ["No qualifications", "GCSEs or equivalent", "A-levels or equivalent", "Apprenticeship qualification", "Bachelor's degree", "Postgraduate degree"]

        },
        {
            "name": "Education-Australia",
            "question": "What is the highest level of education you have completed?",
            "options": ["No qualifications", "High school qualifications up to Year 11", "Year 12 qualification", "Diploma/ Advanced Diploma/ Certificate 3 or 4", "Bachelor's degree", "Postgraduate degree"]
        },
        {
            "name": "Political-UK",
            "question": "Generally speaking, which of the following political parties do you feel most closely aligns with your views?",
            "options":["Conservative", "Green", "Labour", "Liberal Democrat", "Plaid Cymru", "Reform", "Scottish National Party", "Other/ None of the above"]
        },
        {
            "name": "Political-Australia",
            "question": "Generally speaking, which of the following political parties do you feel most closely aligns with your views?",
            "options":["Australian Labor Party", "Liberal Party of Australia", "National Party of Australia", "Australian Greens", "Pauline Hanson's One Nation", "Centre Alliance", "Katter's Australian Party", "An independent", "Other/ None of the above"]
        }
    ]

    for a_data in attributes_data:
        attr = Attributes.objects.create(
            name=a_data["name"],
            question=a_data["question"],
            options=a_data["options"]
        )
        print(f"Created attribute: {attr.name}")

    # Attribute Selection Options (20 items)
    attr_selection_options = [
        "Age",
        "Gender",
        "Living Area (Urban/Rural)",
        "Education Level",
        "Income Level",
        "Employment Status",
        "Marital Status",
        "Parental Status",
        "Race/Ethnicity",
        "Religion",
        "Political Affiliation",
        "Home Ownership",
        "Length of Residency",
        "Military Service",
        "Disability Status",
        "Primary Language",
        "Immigration Status",
        "Occupation Type",
        "Community Involvement",
        "Environmental Concerns",
    ]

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
        
        # Create Pairwise Question (5 times)
        Questions.objects.create(
            type='pairwise',
            topic=topic,
            text="Which candidate do you think might be most appropriate to take your place in the citizens' assembly?",
            count=5
        )
        print(f"Configured pairwise questions (5x) for {topic.short_name}")
             
        # Create Rating Question (5 times)
        # Questions.objects.create(
        #     type='rating',
        #     topic=topic,
        #     text="How closely do you think this individual would represent you?",
        #     count=5
        # )
        # print(f"Configured rating questions (5x) for {topic.short_name}")
             
        # Create Ranking Question (3 times)
        Questions.objects.create(
            type='ranking',
            topic=topic,
            text="Which of the following candidates' point of view might be most important for the work of the Citizens' Assembly? Please rank the 5 candidates, with the most important at the top",
            count=3
        )
        print(f"Configured ranking questions (3x) for {topic.short_name}")

    print("Data population complete.")