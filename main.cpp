#include <cmath>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace rise {

struct NodeMetric {
    double service_fraction;
    double criticality;
};

double weighted_resilience_percent(const std::vector<NodeMetric>& metrics) {
    if (metrics.empty()) {
        throw std::invalid_argument("at least one node metric is required");
    }

    double weighted_service = 0.0;
    double total_weight = 0.0;
    for (const auto& metric : metrics) {
        if (!std::isfinite(metric.service_fraction) ||
            metric.service_fraction < 0.0 || metric.service_fraction > 1.0) {
            throw std::invalid_argument("service fraction must be finite and within [0, 1]");
        }
        if (!std::isfinite(metric.criticality) || metric.criticality <= 0.0) {
            throw std::invalid_argument("criticality must be finite and greater than zero");
        }
        weighted_service += metric.service_fraction * metric.criticality;
        total_weight += metric.criticality;
    }
    return (weighted_service / total_weight) * 100.0;
}

}  // namespace rise

int main(int argc, char** argv) {
    if (argc > 2 || (argc == 2 && std::string(argv[1]) != "--self-test")) {
        std::cerr << "Usage: rise_metrics [--self-test]\n";
        return 2;
    }

    try {
        const double full_service = rise::weighted_resilience_percent({{1.0, 2.0}, {1.0, 1.0}});
        const double weighted_disruption = rise::weighted_resilience_percent({{0.5, 2.0}, {1.0, 1.0}});
        if (std::abs(full_service - 100.0) > 1e-9 ||
            std::abs(weighted_disruption - (200.0 / 3.0)) > 1e-9) {
            std::cerr << "Native metric self-test failed.\n";
            return 1;
        }

        bool rejected_invalid_input = false;
        try {
            (void)rise::weighted_resilience_percent({{1.2, 1.0}});
        } catch (const std::invalid_argument&) {
            rejected_invalid_input = true;
        }
        if (!rejected_invalid_input) {
            std::cerr << "Native metric validation self-test failed.\n";
            return 1;
        }

        std::cout << "RISE native metric kernel: PASS (3 checks)\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "RISE native metric error: " << error.what() << '\n';
        return 1;
    }
}