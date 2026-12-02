{% snapshot scd2_employee_snapshot %}

{{
    config(
        target_schema='snapshots',
        unique_key='Employee_ID',
        strategy='check',
        check_cols=['Department', 'Role', 'Base_Salary', 'Manager_ID', 'Manager_Category']
    )
}}

SELECT
    Employee_ID,
    Department,
    Role,
    Base_Salary,
    Manager_ID,
    Manager_Category,
    silver_updated_at
FROM {{ ref('slv_employees') }}

{% endsnapshot %}
