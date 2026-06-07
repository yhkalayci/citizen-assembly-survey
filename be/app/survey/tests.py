import random
from collections import Counter
from types import SimpleNamespace

from django.test import SimpleTestCase, override_settings

from .views import (
    CONCERN_LEVELS,
    PARTY_CLIMATE_CONCERN_COUNTS,
    PARTY_OPTIONS,
    get_forced_party_and_concern,
    get_party_climate_joint_distribution,
    get_party_concern_eligible_pairs,
    sample_party_concern_pair,
)


class PartyClimateConcernSamplingTests(SimpleTestCase):
    def test_joint_distribution_uses_uniform_empirical_mixture(self):
        mixture_weight = 0.10
        distribution = get_party_climate_joint_distribution(mixture_weight)
        total_count = sum(
            PARTY_CLIMATE_CONCERN_COUNTS[party][concern]
            for party in PARTY_OPTIONS
            for concern in CONCERN_LEVELS
        )
        cell_count = len(PARTY_OPTIONS) * len(CONCERN_LEVELS)

        self.assertAlmostEqual(sum(distribution.values()), 1.0)
        self.assertEqual(set(distribution), {
            (party, concern)
            for party in PARTY_OPTIONS
            for concern in CONCERN_LEVELS
        })

        minimum_probability = mixture_weight / cell_count
        self.assertGreaterEqual(
            min(distribution.values()),
            minimum_probability,
        )
        self.assertAlmostEqual(
            distribution[("Liberal Democrat", "Not at all")],
            minimum_probability,
        )

        empirical_probability = (
            PARTY_CLIMATE_CONCERN_COUNTS["Labour"]["Fairly Concerned"]
            / total_count
        )
        expected_probability = (
            (1 - mixture_weight) * empirical_probability
            + mixture_weight / cell_count
        )
        self.assertAlmostEqual(
            distribution[("Labour", "Fairly Concerned")],
            expected_probability,
        )

    @override_settings(PARTY_CLIMATE_UNIFORM_MIXTURE_WEIGHT=0.10)
    def test_sampling_matches_smoothed_joint_distribution(self):
        sample_count = 60000
        random.seed(20260607)
        distribution = get_party_climate_joint_distribution()

        observed = Counter(
            sample_party_concern_pair()
            for _ in range(sample_count)
        )

        chi_square = sum(
            (observed[pair] - sample_count * probability) ** 2
            / (sample_count * probability)
            for pair, probability in distribution.items()
        )

        # Chi-square goodness-of-fit test with 31 degrees of freedom. The
        # 99.9th percentile is about 61.1; 65 keeps this deterministic test
        # slightly conservative without making it sensitive to one seed.
        self.assertLess(chi_square, 65)

        self.assertGreater(observed[("Liberal Democrat", "Not at all")], 0)
        self.assertGreater(observed[("Plaid Cymru", "Not at all")], 0)

    @override_settings(PARTY_CLIMATE_UNIFORM_MIXTURE_WEIGHT=0.10)
    def test_restricted_sampling_matches_conditional_smoothed_distribution(self):
        participant_party = "Labour"
        participant_concern = "Very Concerned"
        eligible_pairs = get_party_concern_eligible_pairs(
            participant_party,
            participant_concern,
            party_same=False,
            concern_same=False,
        )
        joint_distribution = get_party_climate_joint_distribution()
        normalizer = sum(joint_distribution[pair] for pair in eligible_pairs)
        conditional_distribution = {
            pair: joint_distribution[pair] / normalizer
            for pair in eligible_pairs
        }

        sample_count = 50000
        random.seed(8675309)
        observed = Counter(
            sample_party_concern_pair(eligible_pairs)
            for _ in range(sample_count)
        )

        self.assertEqual(set(observed), set(eligible_pairs))
        self.assertTrue(all(
            party != participant_party and concern != participant_concern
            for party, concern in observed
        ))

        chi_square = sum(
            (observed[pair] - sample_count * probability) ** 2
            / (sample_count * probability)
            for pair, probability in conditional_distribution.items()
        )

        # Chi-square goodness-of-fit test with 20 degrees of freedom. The
        # 99.9th percentile is about 45.3.
        self.assertLess(chi_square, 50)

    @override_settings(PARTY_CLIMATE_UNIFORM_MIXTURE_WEIGHT=0.10)
    def test_forced_party_and_concern_preserves_independent_same_different_design(self):
        participant_party = "Labour"
        participant_concern = "Very Concerned"
        party_attr = SimpleNamespace(id=12, name="Political alignment-UK")
        concern_attr = SimpleNamespace(id=14, name="Climate Concern Level")
        attributes = [party_attr, concern_attr]
        participant_answers = {
            "12": participant_party,
            "14": participant_concern,
        }

        sample_count = 60000
        random.seed(314159)
        observed = Counter()

        for _ in range(sample_count):
            sampled_party, sampled_concern = get_forced_party_and_concern(
                attributes,
                participant_answers,
            )
            observed[(
                sampled_party == participant_party,
                sampled_concern == participant_concern,
            )] += 1

        party_same_count = sum(
            count
            for (party_same, _), count in observed.items()
            if party_same
        )
        concern_same_count = sum(
            count
            for (_, concern_same), count in observed.items()
            if concern_same
        )

        self.assertAlmostEqual(
            party_same_count / sample_count,
            0.5,
            delta=0.01,
        )
        self.assertAlmostEqual(
            concern_same_count / sample_count,
            0.5,
            delta=0.01,
        )

        expected_quadrant_count = sample_count / 4
        chi_square = sum(
            (observed[quadrant] - expected_quadrant_count) ** 2
            / expected_quadrant_count
            for quadrant in [
                (True, True),
                (True, False),
                (False, True),
                (False, False),
            ]
        )

        # Chi-square goodness-of-fit test with 3 degrees of freedom. The
        # 99.9th percentile is about 16.3.
        self.assertLess(chi_square, 20)
