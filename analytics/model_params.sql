-- Table: model_params
CREATE TABLE model_params (
    model_name VARCHAR(50) PRIMARY KEY,
    beta_0 FLOAT,
    beta_1 FLOAT,
    beta_2 FLOAT,
    beta_3 FLOAT,
    last_trained BIGINT
);