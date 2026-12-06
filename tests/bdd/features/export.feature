Feature: Export a DDI file to RDF and read it back
  A user can export a file to Turtle with no database, and ddigraph reads
  its own Turtle back into the same graph.

  Scenario: A Turtle export holds the whole graph
    Given the DDI file "codebook_sample.xml"
    When I export it to Turtle
    Then the export counts as many nodes and relationships as the parse makes
    And reading the Turtle back gives the same nodes and relationships
