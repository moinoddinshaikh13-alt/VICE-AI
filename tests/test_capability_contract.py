import unittest
from dataclasses import FrozenInstanceError

from vice.capability_contract import (
    CapabilityState,
    capability_contracts,
    resolve_capability_state,
)
from vice.capabilities import CAPABILITY_REGISTRY


class StructuredCapabilityContractTests(unittest.TestCase):
    def test_contract_is_exhaustive_and_covers_required_metadata(self):
        contracts = capability_contracts()
        self.assertEqual(set(contracts), set(CAPABILITY_REGISTRY))
        for name, contract in contracts.items():
            with self.subTest(capability=name):
                self.assertEqual(contract.category, name)
                self.assertIn(contract.implementation_status, {"implemented", "deferred"})
                self.assertIsInstance(contract.interfaces, tuple)
                self.assertTrue(contract.dependencies)
                self.assertTrue(contract.prerequisites)
                self.assertTrue(contract.permission_requirement)
                self.assertTrue(contract.verification_method)

    def test_unknown_and_deferred_capabilities_are_not_claimed_supported(self):
        self.assertEqual(resolve_capability_state("not_a_capability"), CapabilityState.UNSUPPORTED)
        self.assertEqual(resolve_capability_state("integrations"), CapabilityState.UNSUPPORTED)

    def test_interface_exposure_is_separate_from_product_implementation(self):
        self.assertEqual(
            resolve_capability_state("browser", interface="settings"),
            CapabilityState.UNSUPPORTED,
        )
        self.assertEqual(
            resolve_capability_state("browser", interface="browser_workspace"),
            CapabilityState.SUPPORTED,
        )

    def test_missing_live_evidence_never_promotes_supported_to_available(self):
        self.assertEqual(resolve_capability_state("applications"), CapabilityState.SUPPORTED)

    def test_all_dependencies_and_prerequisites_must_be_confirmed_for_available(self):
        contract = capability_contracts()["applications"]
        deps = {name: True for name in contract.dependencies}
        prereqs = {name: True for name in contract.prerequisites}
        self.assertEqual(
            resolve_capability_state("applications", dependency_states=deps, prerequisite_states=prereqs),
            CapabilityState.AVAILABLE,
        )

    def test_permission_gate_is_distinct_from_service_readiness(self):
        contract = capability_contracts()["files"]
        deps = {name: True for name in contract.dependencies}
        prereqs = {name: True for name in contract.prerequisites}
        self.assertEqual(
            resolve_capability_state("files", dependency_states=deps, prerequisite_states=prereqs, permission_required=True),
            CapabilityState.PERMISSION_REQUIRED,
        )

    def test_missing_dependency_is_temporarily_unavailable_and_partial_health_is_degraded(self):
        contract = capability_contracts()["browser"]
        deps = {name: False for name in contract.dependencies}
        prereqs = {name: False for name in contract.prerequisites}
        self.assertEqual(
            resolve_capability_state("browser", dependency_states=deps, prerequisite_states=prereqs),
            CapabilityState.TEMPORARILY_UNAVAILABLE,
        )
        deps[contract.dependencies[0]] = True
        self.assertEqual(
            resolve_capability_state("browser", dependency_states=deps, prerequisite_states=prereqs),
            CapabilityState.DEGRADED,
        )


if __name__ == "__main__":
    unittest.main()
