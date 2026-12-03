Feature: Keep each version of a dataset in the store
  The store keeps every generation of a dataset, so a user can see what
  changed between two loads of a file.

  Scenario: An edited label shows as one changed node
    Given a copy of "codebook_sample.xml" stored as dataset "survey"
    When I change the label "Urban Cohort" to "Edited label" and store it again
    Then the store has 2 generations of "survey"
    And the difference holds 1 changed node, labelled "Edited label"
    And the difference adds and removes nothing
