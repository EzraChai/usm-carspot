ALTER TABLE violations
    DROP CONSTRAINT IF EXISTS violations_violation_type_check;

ALTER TABLE violations
    ADD CONSTRAINT violations_violation_type_check
    CHECK (
        violation_type IN (
            'overstay',
            'overtime',
            'double_parking',
            'illegal_parking',
            'incorrect_occupancy_status'
        )
    );
