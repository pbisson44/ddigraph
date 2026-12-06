Feature: Query the graph in memory
  A user can load a file into the in-memory lens and ask it questions with
  ddigraph.query, the same queries every engine answers alike.

  Background:
    Given the DDI file "codebook_sample.xml" loaded into memory as "survey"

  Scenario: Find every variable by name
    When I ask for the name of each Variable, in order
    Then the answer is "Age variable", "Income" and "Zip"

  Scenario: Count the variables
    When I count the Variable nodes
    Then the count is 3
