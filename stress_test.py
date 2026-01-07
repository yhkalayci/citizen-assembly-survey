import argparse
import asyncio
import aiohttp
import random
import time
import uuid
import json
import matplotlib.pyplot as plt
from collections import defaultdict
import logging
from statistics import mean, stdev

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Statistics storage
stats = {
    'timings': defaultdict(list),
    'success': defaultdict(int),
    'failure': defaultdict(int)
}

async def fetch_main_page(session, frontend_url):
    start = time.time()
    try:
        async with session.get(frontend_url + "/") as resp:
            await resp.text()
            duration = time.time() - start
            if resp.status < 400:
                stats['success']['main_page'] += 1
                stats['timings']['main_page'].append(duration)
            else:
                stats['failure']['main_page'] += 1
                logger.error(f"Main page failed: {resp.status}")
    except Exception as e:
        stats['failure']['main_page'] += 1
        logger.error(f"Main page exception: {e}")

async def fetch_survey_page(session, frontend_url):
    # Assuming standard route, or just reusing base_url for SPA simulation
    start = time.time()
    try:
        # User mentioned "fetch main page then survey page". 
        # For a SPA, this might be /survey or just / again.
        async with session.get(frontend_url + "/survey") as resp:
            await resp.text()
            duration = time.time() - start
            if resp.status < 400:
                stats['success']['survey_page'] += 1
                stats['timings']['survey_page'].append(duration)
            else:
                stats['failure']['survey_page'] += 1
    except Exception as e:
        stats['failure']['survey_page'] += 1

async def start_survey(session, base_url, browser_id):
    start = time.time()
    url = f"{base_url}/api/survey/start/"
    payload = {"browser_id": browser_id}
    try:
        async with session.post(url, json=payload) as resp:
            data = await resp.json()
            duration = time.time() - start
            if resp.status < 400:
                stats['success']['start_survey'] += 1
                stats['timings']['start_survey'].append(duration)
                return data
            else:
                stats['failure']['start_survey'] += 1
                logger.error(f"Start survey failed: {resp.status} - {data}")
                return None
    except Exception as e:
        stats['failure']['start_survey'] += 1
        logger.error(f"Start survey exception: {e}")
        return None

async def submit_demographics(session, base_url, browser_id, demographic_info):
    start = time.time()
    url = f"{base_url}/api/survey/demographics/"
    payload = {
        "browser_id": browser_id,
        "demographic_info": demographic_info
    }
    try:
        async with session.post(url, json=payload) as resp:
            data = await resp.json()
            duration = time.time() - start
            if resp.status < 400:
                stats['success']['submit_demographics'] += 1
                stats['timings']['submit_demographics'].append(duration)
                return data
            else:
                stats['failure']['submit_demographics'] += 1
                logger.error(f"Demographics failed: {resp.status} - {data}")
                return None
    except Exception as e:
        stats['failure']['submit_demographics'] += 1
        logger.error(f"Demographics exception: {e}")
        return None

async def submit_survey(session, base_url, browser_id, topics_data, demographic_info):
    start = time.time()
    url = f"{base_url}/api/survey/submit/"
    payload = {
        "browser_id": browser_id,
        "demographic_info": demographic_info,
        "topics": topics_data
    }
    try:
        async with session.post(url, json=payload) as resp:
            data = await resp.json()
            duration = time.time() - start
            if resp.status < 400:
                stats['success']['submit_survey'] += 1
                stats['timings']['submit_survey'].append(duration)
                return data
            else:
                stats['failure']['submit_survey'] += 1
                logger.error(f"Submit survey failed: {resp.status} - {data}")
                return None
    except Exception as e:
        stats['failure']['submit_survey'] += 1
        logger.error(f"Submit survey exception: {e}")
        return None

def generate_demographic_answers(demographic_questions):
    answers = {}
    for q in demographic_questions:
        if q['options']:
            answers[str(q['id'])] = random.choice(q['options'])
        else:
            answers[str(q['id'])] = "Random Answer"
    return answers

def generate_topic_answers(topic):
    topic_data = {
        'pairwise_comparisons': [],
        'candidate_ratings': [],
        'candidate_rankings': [],
        'attribute_selections': []
    }
    
    # Pairwise
    for q in topic.get('pairwise_questions', []):
        chosen = random.choice([q['candidate1']['id'], q['candidate2']['id']])
        topic_data['pairwise_comparisons'].append({
            'candidate1_id': q['candidate1']['id'],
            'candidate2_id': q['candidate2']['id'],
            'chosen_candidate_id': chosen
        })
        
    # Ratings
    for q in topic.get('rating_questions', []):
        # ratings 1-5
        topic_data['candidate_ratings'].append({
            'candidate_id': q['candidate']['id'],
            'rating': random.randint(1, 5)
        })
        
    # Rankings
    for q in topic.get('ranking_questions', []):
        cands = q.get('candidates', [])
        # Assuming ranking is a list of candidate IDs or objects?
        # Based on backend: rk.ranking = ranking_val. 
        # Usually ranking UI returns ordered list. Let's send ordered list of objects or IDs.
        # But backend compares IDs. I'll send the list of candidates shuffled.
        shuffled = cands.copy()
        random.shuffle(shuffled)
        topic_data['candidate_rankings'].append({
            'candidates': cands, # Original list for verification
            'ranking': shuffled  # Shuffled list as the ranking
        })
        
    # Attribute Selection
    for q in topic.get('attribute_selection_questions', []):
        options = q.get('options', [])
        # Select random subset
        k = random.randint(1, len(options))
        selected = random.sample(options, k)
        topic_data['attribute_selections'].append({
            'id': q['id'],
            'selected_attributes': selected
        })
        
    return topic_data

async def client_scenario(client_id, backend_url, frontend_url):
    browser_id = str(uuid.uuid4())
    async with aiohttp.ClientSession() as session:
        # 1. Fetch main page
        await fetch_main_page(session, frontend_url)
        
        # 2. Fetch survey page
        await fetch_survey_page(session, frontend_url)
        
        # 3. Start survey properly
        start_data = await start_survey(session, backend_url, browser_id)
        if not start_data:
            return

        # 4. Randomly fill attribute questions
        demo_questions = start_data.get('demographic info', [])
        demo_answers = generate_demographic_answers(demo_questions)
        
        survey_data = await submit_demographics(session, backend_url, browser_id, demo_answers)
        if not survey_data:
            return
            
        topics = survey_data.get('topics', [])
        
        # 5. Wait 3 minutes
        logger.info(f"Client {client_id}: Waiting 3 minutes...")
        await asyncio.sleep(3 * 10)
        
        all_topics_answers = {}
        
        # Process topics
        # User: "Start survey randomly generate response wait 5 minutes and proceed to second topic then wait 5 minutes and complete the survey."
        
        for i, topic in enumerate(topics):
            logger.info(f"Client {client_id}: Processing topic {topic['short_name']}")
            
            # Generate answers immediately (simulating user reading/answering duration is the wait)
            # OR generate after wait? User says "Start survey... wait 5 mins".
            # I will generate answers then wait 5 mins to simulate the time taken.
            
            t_answers = generate_topic_answers(topic)
            all_topics_answers[topic['short_name']] = t_answers
            
            # Wait 5 minutes
            logger.info(f"Client {client_id}: Waiting 5 minutes for topic {topic['short_name']}...")
            await asyncio.sleep(5 * 10)
            
        # Complete survey
        logger.info(f"Client {client_id}: Submitting survey...")
        await submit_survey(session, backend_url, browser_id, all_topics_answers, demo_answers)
        logger.info(f"Client {client_id}: Done.")

async def main(args):
    logger.info(f"Starting stress test with {args.clients} clients, delta={args.delta}s")
    
    tasks = []
    for i in range(args.clients):
        # Poisson arrival: wait exponential time
        delay = random.expovariate(1.0 / args.delta)
        await asyncio.sleep(delay)
        
        task = asyncio.create_task(client_scenario(i, args.backend_url, args.frontend_url))
        tasks.append(task)
        
    await asyncio.gather(*tasks)
    
    # Output results
    print("\n=== Stress Test Results ===")
    print(f"Total Clients: {args.clients}")
    
    for req_type in stats['timings']:
        count = len(stats['timings'][req_type])
        avg = mean(stats['timings'][req_type]) if count > 0 else 0
        mx = max(stats['timings'][req_type]) if count > 0 else 0
        mn = min(stats['timings'][req_type]) if count > 0 else 0
        succ = stats['success'][req_type]
        fail = stats['failure'][req_type]
        print(f"{req_type}: Count={count}, Avg={avg:.4f}s, Min={mn:.4f}s, Max={mx:.4f}s, Success={succ}, Fail={fail}")

    # Generate Histogram
    plot_histogram()

def plot_histogram():
    plt.figure(figsize=(10, 6))
    
    # Collect all timings into one list with labels
    # Or separate plots? "Measure each request completion times and output histogram"
    # Usually implies a histogram of response times. I'll plot one per request type or overlay.
    
    for req_type, times in stats['timings'].items():
        if times:
            plt.hist(times, bins=20, alpha=0.5, label=req_type)
            
    plt.xlabel('Response Time (s)')
    plt.ylabel('Frequency')
    plt.title('Request Completion Time Histogram')
    plt.legend(loc='upper right')
    plt.grid(True)
    
    output_file = 'stress_test_results.png'
    plt.savefig(output_file)
    print(f"\nHistogram saved to {output_file}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='Stress test for Citizen Assembly Survey')
    parser.add_argument('--clients', type=int, default=200, help='Number of simultaneous clients')
    parser.add_argument('--delta', type=float, default=0.2, help='Average start interval (seconds)')
    parser.add_argument('--backend-url', type=str, default='https://citizens-assembly-survey.com', help='Base URL of the backend')
    parser.add_argument('--frontend-url', type=str, default='https://citizens-assembly-survey.com', help='Base URL of the frontend')
    
    args = parser.parse_args()
    
    asyncio.run(main(args))
