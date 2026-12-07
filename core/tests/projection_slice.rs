//! Тесты projection-runner'а (AUD-T8): побитовая проекция life golden-hash
//! как параметрического среза, с негативным контролем.

use medium_core::projection::{verdict, Slice, GOLDEN_HASH, SIX_OUTCOMES};

#[test]
fn the_golden_slice_reproduces_the_life_reference_bitwise() {
    let slice = Slice::golden();
    let (outcome, hash, _) = verdict(&slice, Some(GOLDEN_HASH));
    assert_eq!(outcome, "passed", "золотой срез обязан воспроизвести эталон");
    assert_eq!(hash, GOLDEN_HASH, "хэш обязан совпасть побитово");
}

/// Негативный контроль: подложенное изменение среза обязано дать `failed`
/// с именем изменившегося параметра — и никакой подгонки эталона.
#[test]
fn a_planted_change_goes_red_by_name() {
    let mut planted = Slice::golden();
    planted.steps = planted.steps - 1;
    let (outcome, hash, detail) = verdict(&planted, Some(GOLDEN_HASH));
    assert_ne!(hash, GOLDEN_HASH, "подложенное изменение обязано сдвинуть хэш");
    assert_eq!(outcome, "failed");
    assert!(
        detail.contains("steps") && detail.contains("не сошёлся побитово"),
        "отказ обязан называть параметр по имени: {detail}"
    );

    // и второй параметр, для симметрии: поле
    let mut planted = Slice::golden();
    planted.rich = planted.rich + 0.1;
    let (outcome, hash, _) = verdict(&planted, Some(GOLDEN_HASH));
    assert_eq!(outcome, "failed");
    assert_ne!(hash, GOLDEN_HASH);
}

/// Шесть исходов, не два: набор фиксирован контрактом.
#[test]
fn the_outcome_set_is_the_six_outcomes() {
    assert_eq!(SIX_OUTCOMES.len(), 6);
    for needed in [
        "passed",
        "failed",
        "void",
        "insensitive by construction",
        "not applicable",
        "inconclusive",
    ] {
        assert!(SIX_OUTCOMES.contains(&needed), "нет исхода {needed}");
    }
}

/// Изменённый срез, не трогающий хэш, честно называется insensitive —
/// это полезный сигнал о мёртвом параметре, а не совпадение.
#[test]
fn an_insensitive_change_is_named_not_fitted() {
    let mut slice = Slice::golden();
    slice.energy = slice.energy + 0.5;
    let (outcome, hash, detail) = verdict(&slice, None);
    if hash == GOLDEN_HASH {
        assert_eq!(outcome, "insensitive by construction");
        assert!(detail.contains("energy"));
    } else {
        assert_eq!(outcome, "not applicable", "без --expect сравнения нет");
    }
}
