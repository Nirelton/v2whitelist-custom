package v2wscanner

import "testing"

func TestConsumeRetryBudgetIsBounded(t *testing.T) {
	budget := int64(2)
	if !consumeRetryBudget(&budget) {
		t.Fatal("first retry should be allowed")
	}
	if !consumeRetryBudget(&budget) {
		t.Fatal("second retry should be allowed")
	}
	if consumeRetryBudget(&budget) {
		t.Fatal("retry budget must reject retries after exhaustion")
	}
	if consumeRetryBudget(&budget) {
		t.Fatal("exhausted retry budget must remain exhausted")
	}
}

func TestConsumeRetryBudgetRejectsNil(t *testing.T) {
	if consumeRetryBudget(nil) {
		t.Fatal("nil retry budget must not allow a retry")
	}
}
