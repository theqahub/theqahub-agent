from agent.discovery.postprocessing.network_classifier import NetworkClassifier


def _assert_equal(actual, expected, label):
    if actual != expected:
        raise AssertionError(f"{label}: expected {expected!r}, got {actual!r}")


def main():
    classifier = NetworkClassifier()
    target_host = "theqahub.es"

    ga_request = classifier._classify_request(
        {
            "url": "https://region1.google-analytics.com/g/collect?v=2",
            "method": "POST",
            "resource_type": "fetch",
            "failure": "net::ERR_ABORTED",
            "status": None,
        },
        target_host,
    )
    _assert_equal(ga_request["severity"], "info", "Google Analytics aborted telemetry")

    youtube_request = classifier._classify_request(
        {
            "url": "https://www.youtube-nocookie.com/api/stats/qoe?event=playback",
            "method": "GET",
            "resource_type": "xhr",
            "failure": "net::ERR_ABORTED",
            "status": None,
        },
        target_host,
    )
    _assert_equal(youtube_request["severity"], "info", "YouTube telemetry aborted")

    api_request = classifier._classify_request(
        {
            "url": "https://theqahub.es/api/login",
            "method": "POST",
            "resource_type": "fetch",
            "failure": None,
            "status": 500,
        },
        target_host,
    )
    _assert_equal(api_request["severity"], "high", "First-party login API 500")

    main_js_request = classifier._classify_request(
        {
            "url": "https://theqahub.es/static/js/main.js",
            "method": "GET",
            "resource_type": "script",
            "failure": "net::ERR_FAILED",
            "status": None,
        },
        target_host,
    )
    _assert_equal(main_js_request["severity"], "critical", "First-party main.js failure")

    print("Network failure severity validation: OK")


if __name__ == "__main__":
    main()
