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
            "short_name": "General Citizen Assembly",
            "description": "Imagine your community is establishing a citizens' assembly that will meet regularly to discuss and make recommendations on various local and regional issues. This assembly will address diverse topics over time, from infrastructure and education to healthcare and economic development. The assembly aims to represent the full diversity of the community.\n\nYou have been selected but cannot participate. Instead, you can help choose who should represent your perspective. You will answer several questions about potential representatives with different demographic backgrounds."
        },
        {
            "short_name": "Climate Change Policy Citizens' Assembly",
            "description": "Now imagine a specialized citizens' assembly is being formed to specifically address climate change policies in your region. This assembly will deliberate on issues such as renewable energy adoption, carbon emission reduction targets, environmental regulations, sustainable transportation, and climate adaptation strategies. The assembly's recommendations will directly influence local and regional climate policy.\n\nAgain, you have been selected but cannot participate. You can help choose who should represent your perspective on climate change policy. You will answer several questions about potential representatives."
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
            "options": ["18-29", "30-44", "45-59", "60-74", "75+"]
        },
        {
            "name": "Gender",
            "question": "What is your gender?",
            "options": ["Male", "Female", "Non-binary", "Prefer not to say", "Other"]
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
            "question": "With which ethnic identity do you most strongly align?",
            "options": ["Asian", "Black", "Mixed or Multiple Race", "White", "Other"]
        },
        {
            "name": "Ethnicity-Australia",
            "question": "With which ethnic identity do you most strongly align?",
            "options": ["Asian", "Black", "Indigenous Australian", "Mixed or Multiple Race", "White", "Other"]
        },
        {
            "name": "Ethnicity-Other",
            "question": "With which ethnic identity do you most strongly align?",
            "options": ["Asian", "Hispanic or Latino", "Mixed or Multiple Race", "Native American", "White", "Other"]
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
            "name": "Education-Other",
            "question": "What is your highest level of education?",
            "options": ["No qualifications", "High school", "Some college", "Bachelor's degree", "Postgraduate degree"]
        },
        {
            "name": "Education-UK",
            "question": "What is your highest level of education?",
            "options": ["No qualifications", "High school qualifications up to GCSE level", "Further education qualifications including A-levels", "Bachelor's degree", "Postgraduate degree", "Apprenticeship qualification or other"]

        },
        {
            "name": "Education-Australia",
            "question": "What is your highest level of education?",
            "options": ["No qualifications", "High school qualifications up to Year 11", "Year 12 qualification", "Diploma/ Advanced Diploma/ Certificate 3 or 4", "Bachelor's degree", "Postgraduate degree"]
        },
        {
            "name": "Political-UK",
            "question": "Generally speaking, which of the following political parties do you feel most closely aligns with your views?",
            "options":["Conservative", "Green", "Labour", "Liberal Democrat", "Plaid Cymru", "Reform", "Scottish National Party", "Other/ None of the above"]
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
        Questions.objects.create(
            type='attribute_selection',
            topic=topic,
            text="Select the top 5 most important demographic attributes",
            options=attr_selection_options,
            count=1
        )
        print(f"Configured attribute selection for {topic.short_name}")
        
        # Create Pairwise Question (5 times)
        Questions.objects.create(
            type='pairwise',
            topic=topic,
            text="Which candidate do you think might be most appropriate to take your place in the citizens' assembly?",
            count=5
        )
        print(f"Configured pairwise questions (5x) for {topic.short_name}")
             
        # Create Rating Question (5 times)
        Questions.objects.create(
            type='rating',
            topic=topic,
            text="How closely do you think this individual would represent you?",
            count=5
        )
        print(f"Configured rating questions (5x) for {topic.short_name}")
             
        # Create Ranking Question (3 times)
        Questions.objects.create(
            type='ranking',
            topic=topic,
            text="Which of the following candidates' point of view might be most important for the work of the Citizens' Assembly? Please rank the 5 candidates, with the most important at the top",
            count=3
        )
        print(f"Configured ranking questions (3x) for {topic.short_name}")

    print("Data population complete.")