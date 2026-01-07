from celery import shared_task
from survey.models import Surveyer, Topic, Attributes, DemographicInfo, PairwiseComparison, CandidateRating, CandidateRanking, AttributeSelections
from .models import Statistics
import random
import datetime
from django.db.models import Count, Avg, F
from django.utils import timezone
import numpy as np
from sklearn.linear_model import SGDClassifier
from sklearn.decomposition import PCA
from sklearn.metrics.pairwise import euclidean_distances
import itertools

class MahalanobisLearner:
    def __init__(self, L):
        self.L = L

    def transform(self, X):
        return X @ self.L

def build_attribute_map(all_attributes):
    attr_map = {} # Maps (attr_name, val) -> idx
    id_map = {}   # Maps (attr_id_str, val) -> idx
    idx = 0
    ordered_attrs = [] # To keep track for profile generation
    
    for attr in all_attributes:
        if attr.options:
            ordered_attrs.append(attr)
            for opt in attr.options:
                attr_map[(attr.name, opt)] = idx
                id_map[(str(attr.id), opt)] = idx
                idx += 1
    return attr_map, id_map, idx, ordered_attrs

def one_hot_encode(data_dict, attr_map, id_map, dim):
    vec = np.zeros(dim)
    for key, val in data_dict.items():
        if (key, val) in attr_map:
            vec[attr_map[(key, val)]] = 1.0
        elif (str(key), val) in id_map:
            vec[id_map[(str(key), val)]] = 1.0
    return vec

def learn_metric_space(rankings, demo_infos, all_attributes):
    attr_map, id_map, dim, ordered_attrs = build_attribute_map(all_attributes)
    
    surveyors_list = []
    winners_list = []
    losers_list = []
    
    for ranking in rankings:
        s_id = ranking.surveyer_id
        if s_id not in demo_infos:
            continue
            
        surveyor_vec = one_hot_encode(demo_infos[s_id].answers, attr_map, id_map, dim)
        candidates = ranking.candidates
        ranked_ids = ranking.ranking 
        
        if not ranked_ids or len(ranked_ids) < 2:
            continue
            
        cand_map = {str(c.get('id')): c for c in candidates}
        
        for i in range(len(ranked_ids)):
            for j in range(i+1, len(ranked_ids)):
                winner_id = str(ranked_ids[i])
                loser_id = str(ranked_ids[j])
                
                if winner_id in cand_map and loser_id in cand_map:
                    winner = cand_map[winner_id]
                    loser = cand_map[loser_id]
                    
                    winner_vec = one_hot_encode(winner, attr_map, id_map, dim)
                    loser_vec = one_hot_encode(loser, attr_map, id_map, dim)
                    
                    surveyors_list.append(surveyor_vec)
                    winners_list.append(winner_vec)
                    losers_list.append(loser_vec)
    
    if not surveyors_list:
         return None, dim, ordered_attrs, attr_map, id_map, {"train accuracy": 0, "test accuracy": 0}

    S = np.stack(surveyors_list)
    W = np.stack(winners_list)
    L_mat = np.stack(losers_list)
    
    # Create pairwise difference features for SVM
    # We want to learn M such that:
    # (s-w)T M (s-w) < (s-l)T M (s-l) - 1
    # sum M_ij * [ (s-w)_i(s-w)_j - (s-l)_i(s-l)_j ] < -1
    # Let phi = (s-l)(s-l)T - (s-w)(s-w)T
    # sum M_ij * phi_ij > 1
    
    diff_W = S - W
    diff_L = S - L_mat
    
    # Outer products (N, dim, dim)
    # Using einsum for cleaner outer product broadcasting
    outer_W = np.einsum('ni,nj->nij', diff_W, diff_W)
    outer_L = np.einsum('ni,nj->nij', diff_L, diff_L)
    
    phi = outer_L - outer_W
    N = phi.shape[0]
    X_train = phi.reshape(N, -1)
    y_train = np.ones(N)
    
    # Use SGDClassifier as a linear SVM
    clf = SGDClassifier(loss='hinge', fit_intercept=False, alpha=0.01, max_iter=1000, random_state=42)
    clf.fit(X_train, y_train)
    
    # Extract learned matrix M
    M_flat = clf.coef_.flatten()
    if M_flat.shape[0] != dim * dim:
        # Should not happen if dim matches
        M = np.zeros((dim, dim))
    else:
        M = M_flat.reshape(dim, dim)
        
    # Enforce PSD and decompose to L
    M = (M + M.T) / 2
    eigvals, eigvecs = np.linalg.eigh(M)
    eigvals[eigvals < 0] = 0 # Clamp negative eigenvalues
    
    # L = sqrt(vals) * vecs.T
    # So that L.T @ L = vecs * sqrt(vals) * sqrt(vals) * vecs.T = vecs * vals * vecs.T = M
    # Note: The original code used s @ L, so distance is ||s@L||^2 = s @ L @ L.T @ s.T ??
    # Original code:
    # self.L = nn.Parameter(...)
    # s_trans = surveyor @ self.L
    # dist = (s_trans - win_trans)**2
    # sum(dist) = ||(s-w) @ L||^2 = (s-w) @ L @ L.T @ (s-w).T
    # So the metric matrix learned implicitly was M = L @ L.T
    # Wait, my derivation above assumed M = L.T @ L. 
    # Let's check original code: self.L.t() @ self.L returned by get_metric_matrix().
    # And distance calculation: torch.sum((s @ L - w @ L)**2) = ||(s-w)L||^2 = ((s-w)L) ((s-w)L)^T = (s-w) L L^T (s-w)^T.
    # So M = L L^T.
    #
    # My derivation above:
    # diff_W = S - W
    # dist = (diff_W @ L) ** 2 ... sum
    # dist = || diff_W @ L ||^2
    #      = (diff_W @ L) @ (diff_W @ L).T
    #      = diff_W @ L @ L.T @ diff_W.T
    # So effectively M = L @ L.T.
    
    # So if I have M, I want L such that M = L @ L.T.
    # M = V @ diag(vals) @ V.T
    # L = V @ diag(sqrt(vals))
    # Then L @ L.T = V @ diag(vals) @ V.T = M.
    
    L_matrix = eigvecs @ np.diag(np.sqrt(eigvals))
    
    model = MahalanobisLearner(L_matrix)
    
    # Calculate training accuracy
    # dist_win = ||(S-W)L||^2
    s_trans = model.transform(S)
    w_trans = model.transform(W)
    l_trans = model.transform(L_mat)
    
    dist_win = np.sum((s_trans - w_trans)**2, axis=1)
    dist_lose = np.sum((s_trans - l_trans)**2, axis=1)
    
    train_acc = np.mean(dist_win < dist_lose)
        
    return model, dim, ordered_attrs, attr_map, id_map, train_acc

def evaluate_model(model, pairwise_comparisons, demo_infos, attr_map, id_map, dim):
    correct = 0
    total = 0
    
    if not model:
        return 0

    for pc in pairwise_comparisons:
        s_id = pc.surveyer_id
        if s_id not in demo_infos:
            continue
            
        surveyor_vec = one_hot_encode(demo_infos[s_id].answers, attr_map, id_map, dim)
        
        cand1 = pc.candidate1
        cand2 = pc.candidate2
        chosen_id = pc.chosen_candidate_id
        
        c1_vec = one_hot_encode(cand1, attr_map, id_map, dim)
        c2_vec = one_hot_encode(cand2, attr_map, id_map, dim)
        
        # Transform
        s_trans = model.transform(surveyor_vec)
        c1_trans = model.transform(c1_vec)
        c2_trans = model.transform(c2_vec)
        
        d1 = np.sum((s_trans - c1_trans)**2)
        d2 = np.sum((s_trans - c2_trans)**2)
        
        predicted_id = cand1.get('id') if d1 < d2 else cand2.get('id')
        
        if str(predicted_id) == str(chosen_id):
            correct += 1
        total += 1
            
    return correct / total if total > 0 else 0

def visualize_metric_space(model, dim, ordered_attrs, attr_map, id_map):
    if not model:
        return {"points": [], "distance_matrix": []}
        
    options_lists = [attr.options for attr in ordered_attrs]
    attr_names = [attr.name for attr in ordered_attrs]
    
    all_combinations = list(itertools.product(*options_lists))
        
    points = []
    vectors = []
    
    for combo in all_combinations:
        config = dict(zip(attr_names, combo))
        vec = one_hot_encode(config, attr_map, id_map, dim)
        proj = model.transform(vec)
        vectors.append(proj)
        points.append({
            "candidate configuration": config,
            "label": "Candidate"
        })
        
    if not vectors:
        return {"points": [], "distance_matrix": []}
        
    vectors_array = np.stack(vectors)
    
    # PCA
    if vectors_array.shape[0] > 1:
        pca = PCA(n_components=2)
        coords = pca.fit_transform(vectors_array)
    else:
        coords = np.zeros((len(vectors), 2))

    # Distance matrix
    # pairwise euclidean distance in the projected space
    dist_matrix = euclidean_distances(vectors_array).tolist()
    
    for i, point in enumerate(points):
        point["x"] = float(coords[i, 0])
        point["y"] = float(coords[i, 1])
        
    return {
        "points": points,
        "distance_matrix": dist_matrix
    }

@shared_task
def compute_statistics():
    topics = Topic.objects.all()
    all_attributes = Attributes.objects.all()
    stats_data = []

    def compute_amce_binary(dataset, attributes):
        amce_results = []
        for attr in attributes:
            attr_name = attr.name
            group_diff = [d['Y'] for d in dataset if d['X'].get(attr_name) == 1]
            group_same = [d['Y'] for d in dataset if d['X'].get(attr_name) == 0]
            
            mean_diff = sum(group_diff) / len(group_diff) if group_diff else 0.0
            mean_same = sum(group_same) / len(group_same) if group_same else 0.0
            
            amce = mean_diff - mean_same
            
            var_diff = mean_diff * (1 - mean_diff)
            var_same = mean_same * (1 - mean_same)
            n_diff = len(group_diff)
            n_same = len(group_same)
            
            se = 0.0
            if n_diff > 0 and n_same > 0:
                se = (var_diff / n_diff + var_same / n_same) ** 0.5
                
            amce_results.append({
                "title": attr_name,
                "stats": [{
                    "value": "Different",
                    "average": round(amce, 4),
                    "confidenceInterval": [round(amce - 1.96*se, 4), round(amce + 1.96*se, 4)]
                }]
            })
        return amce_results

    for topic in topics:
        participating_surveyers = Surveyer.objects.filter(
            pk__in=set(
                list(PairwiseComparison.objects.filter(topic=topic).values_list('surveyer_id', flat=True)) +
                list(CandidateRating.objects.filter(topic=topic).values_list('surveyer_id', flat=True)) +
                list(CandidateRanking.objects.filter(topic=topic).values_list('surveyer_id', flat=True)) +
                list(AttributeSelections.objects.filter(topic=topic).values_list('surveyer_id', flat=True))
            )
        )
        
        total_responses = participating_surveyers.count()
        
        completed_surveyers = participating_surveyers.exclude(completed_at__isnull=True).exclude(started_at__isnull=True)
        avg_time = 0
        if completed_surveyers.exists():
             durations = [(s.completed_at - s.started_at).total_seconds() / 60.0 for s in completed_surveyers]
             if durations:
                 avg_time = sum(durations) / len(durations)

        overall_stats = {
            "totalResponses": completed_surveyers.count(),
            "binaryChoices": PairwiseComparison.objects.filter(surveyer__in=completed_surveyers, topic=topic).count(),
            "ratings": CandidateRating.objects.filter(surveyer__in=completed_surveyers, topic=topic).count(),
            "rankings": CandidateRanking.objects.filter(surveyer__in=completed_surveyers, topic=topic).count(),
            "avgCompletionTime": round(avg_time, 1)
        }

        demographics_stats = []
        participating_surveyer_ids = participating_surveyers.values_list('id', flat=True)
        demo_infos = {d.surveyer_id: d for d in DemographicInfo.objects.filter(surveyer_id__in=participating_surveyer_ids)}

        for attr in all_attributes:
            attr_stat = {
                "title": attr.name,
                "stats": []
            }
            if attr.options:
                for val in attr.options:
                    count = 0
                    for s_id, info in demo_infos.items():
                        ans = info.answers.get(str(attr.id))
                        if not ans:
                            ans = info.answers.get(attr.name)
                        
                        if ans == val:
                            count += 1
                    
                    attr_stat["stats"].append({
                        "value": val,
                        "totalResponses": count
                    })
            demographics_stats.append(attr_stat)

        attr_selection_stats = []
        topic_selections = AttributeSelections.objects.filter(topic=topic)
        total_selections_count = topic_selections.count()
        
        attr_counts = {}
        for sel in topic_selections:
            if sel.selected_attributes:
                for selected_name in sel.selected_attributes:
                    if selected_name in attr_counts:
                        attr_counts[selected_name] += 1
                    else:
                        attr_counts[selected_name] = 1
        
        for attr in attr_counts.keys():
            count = attr_counts[attr]
            percentage = (count / total_selections_count * 100) if total_selections_count > 0 else 0
            attr_selection_stats.append({
                "label": attr,
                "count": count,
                "percentage": round(percentage, 1)
            })

        amce_dataset = []
        pairwise_comparisons = PairwiseComparison.objects.filter(topic=topic)
        
        for pc in pairwise_comparisons:
            surveyer_id = pc.surveyer_id
            if surveyer_id not in demo_infos:
                continue
            
            demographics = demo_infos[surveyer_id].answers
            
            candidates = [pc.candidate1, pc.candidate2]
            chosen_id = pc.chosen_candidate_id
            
            for cand in candidates:
                cand_id = cand.get('id')
                Y = 1 if cand_id == chosen_id else 0
                
                X = {}
                for attr in all_attributes:
                    s_val = demographics.get(str(attr.id)) or demographics.get(attr.name)
                    c_val = cand.get(attr.name)
                    if s_val == c_val:
                        X[attr.name] = 0
                    else:
                        X[attr.name] = 1
                
                amce_dataset.append({
                    'Y': Y,
                    'X': X,
                    'surveyer_id': surveyer_id
                })
        
        amce_result = compute_amce_binary(amce_dataset, all_attributes)
        
        amce_filtered = []
        for filter_attr in all_attributes:
            if not filter_attr.options:
                continue
                
            for filter_val in filter_attr.options:
                target_surveyer_ids = set()
                for s_id, info in demo_infos.items():
                    ans = info.answers.get(str(filter_attr.id))
                    if not ans:
                        ans = info.answers.get(filter_attr.name)
                    
                    if ans == filter_val:
                        target_surveyer_ids.add(s_id)
                
                filtered_dataset = [d for d in amce_dataset if d['surveyer_id'] in target_surveyer_ids]
                
                if filtered_dataset:
                    filtered_stats = compute_amce_binary(filtered_dataset, all_attributes)
                    amce_filtered.append({
                        "filter": f"{filter_attr.name}: {filter_val}",
                        "stats": filtered_stats
                    })

        # Metric Space Learning
        topic_rankings = CandidateRanking.objects.filter(topic=topic)
        metric_space_result = {
            "train_results": {"train accuracy": 0, "test accuracy": 0},
            "points": [],
            "distance_matrix": []
        }
        
        if topic_rankings.exists():
             model, dim, ordered_attrs, attr_map, id_map, train_acc = learn_metric_space(topic_rankings, demo_infos, all_attributes)
             if model:
                 pairwise_comparisons = PairwiseComparison.objects.filter(topic=topic)
                 test_acc = evaluate_model(model, pairwise_comparisons, demo_infos, attr_map, id_map, dim)
                 
                 viz_data = visualize_metric_space(model, dim, ordered_attrs, attr_map, id_map)
                 metric_space_result = {
                     "train_results": {"train accuracy": train_acc, "test accuracy": test_acc},
                     "points": viz_data["points"],
                     "distance_matrix": viz_data["distance_matrix"]
                 }

        topic_stats = {
            "topic": topic.tab_name,
            "overallStats": overall_stats,
            "demographics": demographics_stats,
            "amce": amce_result,
            "amce_filtered": amce_filtered, 
            "metric_space": metric_space_result,
            "attributeSelection": attr_selection_stats
        }

        stats_data.append(topic_stats)

    stats = Statistics.objects.create(data=stats_data)
    return f"Statistics created with id {stats.id}"
