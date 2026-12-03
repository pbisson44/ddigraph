Feature: Connection settings
  ddigraph reads its connection from DDIGRAPH_* variables, or from the
  NEO4J_* names an Aura .env file uses.

  Scenario: The Aura names are enough
    Given the environment sets NEO4J_URI to "neo4j+s://xxxx.databases.neo4j.io"
    And the environment sets NEO4J_DATABASE to "aura-db"
    When I read the settings
    Then the Neo4j URI is "neo4j+s://xxxx.databases.neo4j.io"
    And the Neo4j database is "aura-db"

  Scenario: A DDIGRAPH_ name wins over the Aura one
    Given the environment sets NEO4J_URI to "neo4j+s://xxxx.databases.neo4j.io"
    And the environment sets DDIGRAPH_NEO4J_URI to "bolt://localhost:7687"
    When I read the settings
    Then the Neo4j URI is "bolt://localhost:7687"

  Scenario: A neo4j+s address sets TLS itself
    Given the environment sets NEO4J_URI to "neo4j+s://xxxx.databases.neo4j.io"
    And the environment sets DDIGRAPH_ENCRYPTED to "true"
    When I read the settings
    Then the driver gets no TLS options
    And a warning says the URI sets TLS itself
