from app.services.browser.action_policy import PolicyLevel, classify_action
from app.services.browser.actions import parse_action
from app.services.browser.inspector import PageElement, PageSnapshot


def _snap(*els):
    return PageSnapshot(url="https://s.test/", title="t", text="", headings=[], elements=list(els), signals={}, scroll={})


def test_ads_denied_even_with_purchase_words_and_skip_ad_allowed():
    ad = PageElement("e1", "a", "link", "Great deal", {"ad": True, "href": "/x"})
    skip = PageElement("e2", "button", "button", "Skip Ad", {"skip_ad": True})
    snap = _snap(ad, skip)
    assert classify_action(parse_action({"action": "click", "ref": "e1"}), snap).level == PolicyLevel.DENY
    assert classify_action(parse_action({"action": "download", "ref": "e1"}), snap).level == PolicyLevel.DENY
    assert classify_action(parse_action({"action": "click", "ref": "e2"}), snap).level == PolicyLevel.ALLOW
    nav = parse_action({"action": "navigate", "url": "https://www.googleadservices.com/pagead/aclk?sa=L"})
    assert classify_action(nav, snap).level == PolicyLevel.DENY
    assert classify_action(parse_action({"action": "navigate", "url": "https://shop.test/p?gclid=abc"}), snap).level == PolicyLevel.DENY
    assert classify_action(parse_action({"action": "navigate", "url": "https://shop.test/p"}), snap).level == PolicyLevel.ALLOW
