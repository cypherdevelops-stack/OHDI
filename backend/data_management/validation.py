from decimal import Decimal, InvalidOperation

from .models import Indicator, ValidationRule


def _default_message(rule, indicator):
    if rule.rule_type == ValidationRule.RuleType.RANGE:
        return f"{indicator.name} must be between {rule.minimum_value} and {rule.maximum_value}."
    if rule.rule_type == ValidationRule.RuleType.NON_NEGATIVE:
        return f"{indicator.name} must be zero or greater."
    if rule.rule_type == ValidationRule.RuleType.INTEGER:
        return f"{indicator.name} must be a whole number."
    if rule.rule_type == ValidationRule.RuleType.ALLOWED_VALUES:
        return f"{indicator.name} must be one of the configured allowed values."
    return f"{indicator.name} does not satisfy its comparison rule."


def _compare(left, operator, right):
    return {
        ValidationRule.ComparisonOperator.LTE: left <= right,
        ValidationRule.ComparisonOperator.GTE: left >= right,
        ValidationRule.ComparisonOperator.LT: left < right,
        ValidationRule.ComparisonOperator.GT: left > right,
        ValidationRule.ComparisonOperator.EQ: left == right,
    }.get(operator, True)


def validate_values(values_by_code, indicators=None):
    """Return structured validation issues for a code-to-Decimal mapping."""
    if indicators is None:
        indicators = Indicator.objects.filter(code__in=values_by_code).prefetch_related("validation_rules")
    issues = []
    for indicator in indicators:
        if indicator.code not in values_by_code:
            continue
        value = values_by_code[indicator.code]
        if value < indicator.minimum_value or value > indicator.maximum_value:
            issues.append({
                "dimension": "validity", "severity": "error", "code": indicator.code,
                "message": f"{indicator.name} is outside the configured indicator range ({indicator.minimum_value}–{indicator.maximum_value}).",
            })
        for rule in indicator.validation_rules.filter(is_active=True):
            passed = True
            if rule.rule_type == ValidationRule.RuleType.RANGE:
                passed = (rule.minimum_value is None or value >= rule.minimum_value) and (rule.maximum_value is None or value <= rule.maximum_value)
            elif rule.rule_type == ValidationRule.RuleType.NON_NEGATIVE:
                passed = value >= 0
            elif rule.rule_type == ValidationRule.RuleType.INTEGER:
                passed = value == value.to_integral_value()
            elif rule.rule_type == ValidationRule.RuleType.ALLOWED_VALUES:
                try:
                    allowed = {Decimal(item.strip()) for item in rule.allowed_values.split(",") if item.strip()}
                except (InvalidOperation, ValueError):
                    allowed = set()
                passed = value in allowed
            elif rule.rule_type == ValidationRule.RuleType.COMPARE:
                other_code = rule.comparison_indicator.code if rule.comparison_indicator_id else None
                other_value = values_by_code.get(other_code)
                passed = other_value is None or _compare(value, rule.comparison_operator, other_value)
            if not passed:
                issues.append({
                    "dimension": "validity" if rule.rule_type != ValidationRule.RuleType.COMPARE else "consistency",
                    "severity": rule.severity.lower(), "code": indicator.code,
                    "message": rule.message or _default_message(rule, indicator),
                })
    return issues


def blocking_issues(issues):
    return [issue for issue in issues if issue.get("severity") == ValidationRule.Severity.ERROR.lower()]
